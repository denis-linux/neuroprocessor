#!/usr/bin/env python3
"""Offline regression checks for the Qwen agent; no model or GPU required."""
import ast
import importlib.util
import pathlib
import types
import tempfile
import unittest
from unittest import mock

HERE=pathlib.Path(__file__).parent
SOURCE=HERE/'linux_agent.py'
ast.parse(SOURCE.read_text(),filename=str(SOURCE))
spec=importlib.util.spec_from_file_location('qwen_agent_under_test',SOURCE)
agent=importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)

class AgentRegression(unittest.TestCase):
    def test_multiple_unlabeled_shell_blocks(self):
        message='''First:
```
echo checking
```
```bash
systemctl show -p ActiveState example.service
```'''
        blocks=agent.extract_scripts(message)
        self.assertEqual(len(blocks),2)
        self.assertEqual(blocks[1],'systemctl show -p ActiveState example.service')

    def test_ignore_echo_only(self):
        self.assertTrue(agent.echo_only('set -euo pipefail\necho "Hello"\nprintf "Ready"'))
        self.assertFalse(agent.echo_only('echo "Check"\nsystemctl show example.service'))

    def test_instruction_written_compactly_and_reused(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(agent,'INSTRUCTIONS',pathlib.Path(tmp)):
            agent.save_instruction('disable_linux_service_autostart.md','when service autostart should be disabled',
                ['Identify target','Check state','Skip changes if already disabled'],
                'UnitFileState disabled and inactive','Do not retry same script')
            p=pathlib.Path(tmp)/'disable_linux_service_autostart.md'
            self.assertTrue(p.exists())
            self.assertLess(len(p.read_text()),1400)
            self.assertIn('3. Skip changes',p.read_text())
            agent.save_instruction('disable_linux_service_autostart.md','same category',
                ['Check actual service','Verify result'],'service disabled','avoid assumptions')
            self.assertEqual(len(list(pathlib.Path(tmp).glob('*.md'))),1)
            self.assertIn('Check actual service',p.read_text())

    def test_retrieve_relevant_instruction_only(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(agent,'INSTRUCTIONS',pathlib.Path(tmp)):
            p=pathlib.Path(tmp)
            (p/'disable_autostart.md').write_text('Check systemd state')
            (p/'other_task.md').write_text('UNRELATED PRIVATE CONTENT')
            with mock.patch.object(agent,'ask',return_value='["disable_autostart.md"]'):
                text=agent.instruction_context('Disable a service')
            self.assertIn('Check systemd state',text)
            self.assertNotIn('UNRELATED',text)

    def test_generated_python_fenced_and_plain(self):
        source='def convert(readings):\n    return [(label, value / 1000) for label, value in readings]\n'
        fenced='Explanation:\n'+chr(96)*3+'python\n'+source+chr(96)*3
        self.assertEqual(agent.extract_generated_python(fenced),source.strip())
        self.assertEqual(agent.extract_generated_python(source),source.strip())
        fn=agent.validate_cpu_temperature_tool(source)
        self.assertEqual(fn([['CPU',42500]]),[('CPU',42.5)])

    def test_generated_python_rejects_prose_and_unsafe_calls(self):
        self.assertRaises(ValueError,agent.extract_generated_python,'I will create a tool')
        source='def convert(readings):\n    return __import__("os").system("id")'
        self.assertRaises(ValueError,agent.validate_cpu_temperature_tool,source)

if __name__=='__main__':
    unittest.main()
