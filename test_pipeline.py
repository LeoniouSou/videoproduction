"""No network or paid credits required."""
import json,sys,unittest,tempfile,shutil
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'scripts'))
from prepare import build,produce,speak
from unittest.mock import patch
from daylight_v4 import copydesk,planning
from daylight_v4.base import read
example=root/'examples'/'zstu'

class SpeechApproval(unittest.TestCase):
 def test_unapproved_speech_never_calls_paid_service(self):
  sample=root/'examples'/'daylight'
  with tempfile.TemporaryDirectory() as tmp, patch('urllib.request.urlopen') as network:
   d=Path(tmp)
   planning.select(read(sample/'brief.json'),'S',d/'selected')
   plan=read(sample/'speech.json')
   folder=copydesk.draft(d/'selected/S/selected.json',plan)
   with self.assertRaisesRegex(ValueError,'copy_folder'):
    speak(plan,d)
   plan['copy_folder']=str(folder.relative_to(d))
   with self.assertRaisesRegex(ValueError,'等待用户'):
    speak(plan,d)
   copydesk.approve(folder,'sample-demo01-S-speech-c1')
   plan['beats'][0]['text']+=' Extra claim.'
   with self.assertRaisesRegex(ValueError,'句序'):
    speak(plan,d)
   network.assert_not_called()
   self.assertFalse((d/'raw.mp3').exists())

class Pipeline(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
  self.d=d=Path(tmp.name)
  p=json.loads((root/'references/plan.json').read_text(encoding='utf8'))
  p['beats']=[p['beats'][i] for i in [0,7,10,13,16,23]]
  p['school']='Demo School';p['break_rows']=[3,4];p['beats'][0]['host']=True
  for i,z in enumerate(p['beats']):
   n=['h1.jpg','a2.jpg','campus_2.jpg','d4.jpg','i2.jpg','campus_1.jpg'][i]
   z['shots']=[[n,'fixture']];shutil.copy(example/n,d/n)
  shutil.copy(example/p['background'],d/p['background'])
  shutil.copy(example/'voice.mp3',d/'raw.mp3')
  build(p,d)
  self.job=d/'job.json';self.data=json.loads(self.job.read_text(encoding='utf8'))
 def render(self):
  self.job.write_text(json.dumps(self.data),encoding='utf8')
  produce(self.job,self.d/'output','preview')
 def test_new_job(self):
  self.render();self.assertTrue((self.d/'output'/'shots.jpg').exists())
 def test_duplicates(self):
  shutil.copy(self.d/'h1.jpg',self.d/'a2.jpg')
  with self.assertRaisesRegex(ValueError,'Repeated file'):self.render()
 def test_bd(self):
  self.data['bd'].pop('stack')
  with self.assertRaisesRegex(ValueError,'BD map'):self.render()
 def test_cta(self):
  self.data['keyword']='WRONG'
  with self.assertRaisesRegex(ValueError,'DM keyword'):self.render()
 def test_program_contact_card(self):
  del self.data['keyword']
  self.data['dm_request']='program_contact'
  with self.assertRaisesRegex(ValueError,'Missing DM request'):self.render()
  self.data['lines'][-1][2]=planning.cta(self.data)
  self.render()
  self.assertTrue((self.d/'output'/'shots.jpg').is_file())
 def test_outside_path(self):
  self.data['media'][0][1]='../private.jpg'
  with self.assertRaisesRegex(ValueError,'Missing local asset'):self.render()
if __name__=='__main__':unittest.main()
