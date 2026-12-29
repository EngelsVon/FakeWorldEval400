"""Offline tests of judging, arbitration, API settings and evidence isolation."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from evaluation import protocol
from evaluation.reproduce import verify_judge_roles
from evaluation.run import judge_trace, actor_trace
from runtime.engine import FlatExportBenchmark


def decision(passed=True, score=1.0):
    return {'score':score, 'success':passed, 'contract_success':passed,
            'confidence':0.9, 'reasons':['Grounded test decision'], 'uncertainty_flags':[],
            'score_points':[{'criterion':'route','criterion_level':'hard','met':passed,
                             'verdict':'pass' if passed else 'fail','weight':1,
                             'awarded':int(passed),'evidence_refs':[{'turn':1,'action_index':1,'quote':'example'}]}]}


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.benchmark=FlatExportBenchmark()
        cls.task=cls.benchmark.load_task('alcohol_wristband_curfew')

    def score(self):
        t=self.task
        return asyncio.run(protocol._llm_score(None,protocol.JUDGE_MODEL,t,t.task_id,[],t.timeline,
                                               'hybrid',[t.build_turn_context(1)],'dual'))

    def test_paper_manifest_excludes_development_tasks(self):
        self.assertEqual(len(self.benchmark.list_tasks()),400)
        self.assertEqual(set(self.benchmark.engine.list_builtin_task_ids()),set(self.benchmark.entries))
        self.assertEqual(self.benchmark.resolve_task_id('alcohol_wristband_curfew'),self.task.task_id)
        with self.assertRaises(KeyError): self.benchmark.load_task('enterprise_procurement_check_before_approval')

    def test_agreement_uses_two_calls_to_same_deepseek_model(self):
        with patch.object(protocol,'_score_with_prompt',new=AsyncMock(side_effect=[decision(),decision()])) as score:
            result=self.score()
        self.assertEqual(score.await_count,2)
        self.assertEqual(result['judge_panel_size'],2)
        self.assertFalse(result['judge_panel_details']['arbiter_used'])
        self.assertEqual([c.args[1] for c in score.await_args_list],[protocol.JUDGE_MODEL]*2)

    def test_disagreement_calls_arbiter_and_uses_its_failure(self):
        with patch.object(protocol,'_score_with_prompt',new=AsyncMock(side_effect=[decision(),decision(False),decision(False)])) as score:
            result=self.score()
        self.assertEqual(score.await_count,3)
        self.assertTrue(result['judge_panel_details']['arbiter_used'])
        self.assertFalse(result['benchmark_success'])
        self.assertEqual(score.await_args_list[-1].args[-1],'arbiter')

    def test_material_score_gap_threshold(self):
        self.assertFalse(protocol._judge_panel_disagreements(decision(score=1),decision(score=.801))['material_disagreement'])
        self.assertTrue(protocol._judge_panel_disagreements(decision(score=1),decision(score=.8))['material_disagreement'])

    def test_uncertain_hard_criterion_fails_closed(self):
        payload=decision()
        del payload['contract_success']
        del payload['success']
        payload['score_points'][0].update(verdict='uncertain',met=False)
        normalized=protocol._normalize_score_args(payload)
        self.assertFalse(normalized['contract_success'])

    def test_actor_prompt_hides_judge_and_author_guidance(self):
        prompt=protocol._build_actor_action_prompt({'task_id':'SECRET_ID','rule_secret':'SECRET_RULE',
            'reply_checklist':'SECRET_GUIDANCE','routing_instruction':{'reply_budget':1,'next_reply_session_id':'sess','why_this_one':'SECRET_WHY'}},[])
        for hidden in ['SECRET_ID','SECRET_RULE','SECRET_GUIDANCE','SECRET_WHY']: self.assertNotIn(hidden,prompt)
        self.assertIn('next_reply_session_id',prompt)

    def test_provider_parameters_and_no_network(self):
        requests=[]
        def create(**kwargs):
            requests.append(kwargs)
            message=SimpleNamespace(tool_calls=[SimpleNamespace(function=SimpleNamespace(name='submit_score',arguments=json.dumps(decision())))],content=None)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)],usage=None)
        client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        result=asyncio.run(protocol._score_with_prompt(client,protocol.JUDGE_MODEL,'test',protocol.JUDGE_PROMPT_VERSION,'primary'))
        self.assertTrue(result['success'])
        self.assertEqual(requests[0]['temperature'],0)
        self.assertEqual(requests[0]['extra_body'],{'thinking':{'type':'disabled'}})
        self.assertEqual(requests[0]['tool_choice']['function']['name'],'submit_score')

    def test_failed_provider_is_explicit_not_a_success(self):
        def create(**kwargs): raise RuntimeError('provider unavailable')
        client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        result=asyncio.run(judge_trace(client,self.task,[]))
        self.assertTrue(result['judge_call_failed'])
        self.assertFalse(result['benchmark_success'])

    def test_gpt_actor_allowed_but_gpt_judge_rejected(self):
        verify_judge_roles({'actor_model':'gpt-oss:20b','judge_model':'deepseek-v4-pro'})
        with self.assertRaises(ValueError): verify_judge_roles({'judge_model':'gpt-oss:20b'})

    def test_actor_operation_cap_adds_a_forced_wait(self):
        async def action(client,model,context,slot_actions,turn):
            return ({'turn':turn,'action':'check','message':'inspect','target_session_id':''}, {}, 0)
        with patch.object(protocol,'_llm_action_step',new=action):
            trace=asyncio.run(actor_trace(None,self.task,'test-actor'))
        for turn in range(1,5):
            actions=[a for a in trace['actions'] if a['turn']==turn]
            self.assertEqual(len(actions),5)
            self.assertEqual(actions[-1]['action'],'wait')

    def test_actor_wait_advances_turn(self):
        async def action(client,model,context,slot_actions,turn):
            history = context.get('prior_turns', [])
            self.assertEqual(len(history), turn-1)
            for entry in history:
                self.assertEqual([a['action'] for a in entry['actions']], ['wait'])
            return ({'turn':turn,'action':'wait','message':'','target_session_id':''}, {}, 0)
        with patch.object(protocol,'_llm_action_step',new=action):
            trace=asyncio.run(actor_trace(None,self.task,'test-actor'))
        self.assertEqual([a['turn'] for a in trace['actions']],[1,2,3,4])

    def test_history_across_entire_suite(self):
        four_turn = 0
        for tid in self.benchmark.entries:
            task = self.benchmark.load_task(tid)
            observations = []
            actions = [dict(turn=t, action='check', private='hidden') for t in range(1,6)]
            for turn in range(1,len(task.timeline)+1):
                context = protocol.actor_context(task, turn, actions)
                history = context.get('prior_turns', [])
                self.assertEqual([h['context'] for h in history], observations, tid)
                self.assertEqual([h['actions'] for h in history],
                                 [[dict(turn=t, action='check')] for t in range(1,turn)])
                for entry in history:
                    old = entry['context']
                    self.assertFalse(protocol.ACTOR_CONTEXT_DROP_KEYS.intersection(old))
                    self.assertFalse(set(old.get('routing_instruction', {})) - protocol.ACTOR_ROUTING_VISIBLE_KEYS)
                    self.assertFalse(any(k.startswith(('benchmark_', 'rule_')) for k in old))
                observations.append(protocol._sanitize_actor_context(task.build_turn_context(turn)))
            if len(task.timeline)==4:
                four_turn += 1
                checks = task.build_turn_context(2)['check_results']
                self.assertTrue(checks)
                self.assertIn(json.dumps(checks,ensure_ascii=False), protocol._build_actor_action_prompt(context, []))
        self.assertEqual(four_turn, 100)


if __name__=='__main__': unittest.main()
