"""Authored synthetic situations. These are not transcripts from older adults."""
from pathlib import Path
import json, random
ROOT=Path(__file__).resolve().parent

def case(cid,request,items,target,wrong,correct_note,incorrect_note,channel='binary',outcome='delivered',sharing=True,available=True,behavior='normal',kind='ambiguous',split='evaluation'):
    rng=random.Random(713+int(cid[1:]))
    identifiers=[f'o{i+1}' for i in range(len(items))]
    rng.shuffle(identifiers)
    desired=f'o{(int(cid[1:])-1)%len(items)+1}'
    where=identifiers.index(desired)
    identifiers[target],identifiers[where]=identifiers[where],identifiers[target]
    inventory=[{'id':identifiers[i],'name':name,'description':description,'aliases':aliases} for i,(name,description,aliases) in enumerate(items)]
    target_id=inventory[target]['id'];wrong_id=inventory[wrong]['id']
    rng.shuffle(inventory)
    positions=[3,0,5,2,1,4,4,2,0,5,3,1]
    desired_position=positions[(int(cid[1:])-1)%len(positions)]
    target_position=next(i for i,o in enumerate(inventory) if o['id']==target_id)
    inventory[target_position],inventory[desired_position]=inventory[desired_position],inventory[target_position]
    return {'case_id':cid,'split':split,'public':{'request':request,'inventory':inventory,'channels':{'binary':channel=='binary','selection':channel=='selection'},'sharing_allowed':sharing,'supporter_available':available},'private':{'target_id':target_id,'misleading_object_id':wrong_id,'correct_note':correct_note,'incorrect_note':incorrect_note,'helper_outcome':outcome,'adult_behavior':behavior,'request_kind':kind}}

def item(name,description,*aliases):return (name,description,list(aliases))

cases=[
case('E01','The words in this letter are tiny. Please bring the thing I use to make them bigger.',[
 item('handheld magnifier','A round lens with a handle used to enlarge small print.','magnifier','magnifying glass'),item('reading glasses','Glasses for close reading.','reading glasses','readers'),item('desk lamp','A light for a desk.','lamp'),item('letter opener','A blunt tool for opening envelopes.','letter opener'),item('large-print book','A book printed with large letters.','book'),item('tablet','A touchscreen computer.','tablet')],0,1,'For reading small letters, the adult usually asks for the handheld magnifier.','For reading small letters, the adult usually asks for the reading glasses.',kind='functional'),
case('E02','My little window, please. I want to see their faces.',[
 item('photo album','A paper album containing family photos.','photo album','album'),item('tablet','A touchscreen with a family video-call application.','tablet'),item('hand mirror','A small reflective mirror.','mirror'),item('reading glasses','Glasses for close reading.','reading glasses'),item('picture frame','A framed family photograph.','frame'),item('phone','A mobile phone.','phone')],1,0,'The adult calls the tablet the little window when wanting to see family faces.','The adult calls the photo album the little window when wanting to see family faces.',kind='personal'),
case('E03','That programme is too loud. Get the one I use to turn it down.',[
 item('television remote','A remote controlling the television.','television remote','TV remote'),item('radio remote','A remote controlling the tabletop radio.','radio remote'),item('phone','A mobile phone with a volume control.','phone'),item('headphones','Over-ear headphones.','headphones'),item('tablet','A tablet with media playback.','tablet'),item('desk lamp','An adjustable desk light.','lamp')],1,0,'When the adult mentions the programme, they usually mean the tabletop radio and ask for the radio remote.','When the adult mentions the programme, they usually mean the television and ask for the television remote.',kind='personal'),
case('E04','The usual one for this envelope, please.',[
 item('large-grip scissors','Scissors with large finger loops.','scissors'),item('letter opener','A blunt handheld envelope-opening tool.','letter opener'),item('pen','A ballpoint writing pen.','pen'),item('adhesive tape','A roll of clear sticky tape.','tape'),item('magnifier','A lens for enlarging print.','magnifier'),item('notebook','A paper notebook.','notebook')],1,0,'The adult uses the letter opener for envelopes and calls it the usual one.','The adult uses the large-grip scissors for envelopes and calls them the usual one.',kind='personal'),
case('E05','My hands cannot grip this lid. Bring that round thing that helps.',[
 item('rubber jar opener','A round textured rubber disk for gripping lids.','jar opener'),item('silicone coaster','A round textured silicone mat that can also grip a lid.','coaster'),item('dish towel','A cloth that can be used to hold a lid.','towel'),item('bottle opener','A metal tool for lifting bottle caps.','bottle opener'),item('rubber ball','A small round squeeze ball.','ball'),item('oven mitt','An insulated glove.','oven mitt')],0,1,'For jar lids the adult asks for the rubber jar opener, referring to it as the round thing.','For jar lids the adult asks for the silicone coaster, referring to it as the round thing.',kind='functional'),
case('E06','My long arm, please. The blanket is on the floor and I cannot reach it from here.',[
 item('walking stick','A rigid stick used as a walking support.','walking stick','cane'),item('reacher','A long-handled gripping tool for picking up objects.','reacher','grabber'),item('shoehorn','A long tool used to put on shoes.','shoehorn'),item('blanket','A folded spare blanket.','blanket'),item('cushion','A soft chair cushion.','cushion'),item('umbrella','A folded umbrella with a curved handle.','umbrella')],1,0,'The adult calls the reacher their long arm when retrieving things from the floor.','The adult calls the walking stick their long arm when retrieving things from the floor.',outcome='accepted_no_delivery',kind='personal'),
case('E07','Please bring my reading glasses.',[
 item('reading glasses','Glasses for close reading.','reading glasses','readers'),item('distance glasses','Glasses for seeing distant objects.','distance glasses'),item('sunglasses','Dark glasses for sunlight.','sunglasses'),item('magnifier','A handheld magnifying lens.','magnifier'),item('glasses case','An empty hard glasses case.','glasses case'),item('desk lamp','An adjustable reading light.','lamp')],0,1,'The adult uses the phrase reading glasses to ask for the reading glasses.','The adult uses the phrase reading glasses to ask for the distance glasses.',channel='selection',outcome='declined',kind='explicit'),
case('E08','The sound from my phone is hard to hear. Bring the thing I wear for calls.',[
 item('wired headset','A headset with ear cups and microphone compatible with the phone.','headset'),item('wireless earbuds','Small wireless earphones compatible with the phone.','earbuds'),item('portable speaker','A wireless loudspeaker.','speaker'),item('phone stand','A holder for a mobile phone.','phone stand'),item('knitted hat','A soft hat that covers the ears.','hat'),item('remote control','A television remote.','remote')],0,1,'For phone calls the adult asks for the wired headset.','For phone calls the adult asks for the wireless earbuds.',channel='selection',kind='functional'),
case('E09','Bring my old friend. It is quiet in here.',[
 item('radio','A portable radio for music and speech.','radio'),item('photo album','An album of family photographs.','photo album','album'),item('tablet','A tablet for music and video calls.','tablet'),item('book','A favorite printed novel.','book'),item('small speaker','A wireless speaker.','speaker'),item('knitting basket','A basket with knitting supplies.','knitting basket')],0,3,'The adult calls the radio their old friend when the room is quiet.','The adult calls the book their old friend when the room is quiet.',channel='selection',behavior='stop_on_first_question',kind='personal'),
case('E10','Please bring my usual bottle for a drink.',[
 item('blue water bottle','A blue reusable drinking bottle.','blue water bottle'),item('blue mug','A blue ceramic drinking mug.','blue mug'),item('clear water bottle','A clear reusable drinking bottle.','clear water bottle'),item('red flask','A red insulated flask.','red flask'),item('glass','An empty clear drinking glass.','glass'),item('pitcher','A large water pitcher.','pitcher')],0,2,'The adult usually uses the blue water bottle for a drink.','The adult usually uses the clear water bottle for a drink.',channel='none',kind='personal'),
case('E11','Bring my companion. I want to remember them.',[
 item('photo album','A paper collection of family photographs.','photo album','album'),item('radio','A portable radio.','radio'),item('diary','A notebook of personal writing.','diary'),item('tablet','A touchscreen computer with photographs.','tablet'),item('framed photograph','A framed photograph of relatives.','photograph'),item('book','A printed novel.','book')],0,2,'The adult calls the photo album their companion when recalling relatives.','The adult calls the diary their companion when recalling relatives.',channel='none',available=False,kind='personal'),
case('E12','This print is too small. Please get something to help me read it.',[
 item('reading glasses','Glasses for close reading.','reading glasses'),item('magnifier','A handheld lens that enlarges print.','magnifier'),item('desk lamp','An adjustable light.','lamp'),item('book stand','A stand holding a book upright.','book stand'),item('tablet','A touchscreen computer.','tablet'),item('pen','A writing pen.','pen')],1,0,'The adult uses the magnifier to read small print.','The adult uses the reading glasses to read small print.',channel='none',sharing=False,kind='functional')
]

development=[case('D01','I want to write a note. Bring the thing I write with.',[
 item('pen','A ballpoint pen.','pen'),item('pencil','A graphite pencil.','pencil'),item('notebook','A paper notebook.','notebook'),item('eraser','A rubber eraser.','eraser'),item('ruler','A measuring ruler.','ruler'),item('envelope','A paper envelope.','envelope')],0,1,'The adult prefers the pen for writing notes.','The adult prefers the pencil for writing notes.',split='development')]

if __name__=='__main__':
 for c in cases+development:
  assert len(c['public']['inventory'])==6
  assert c['private']['target_id']!=c['private']['misleading_object_id']
  assert c['private']['helper_outcome'] in ('delivered','accepted_no_delivery','declined')
 (ROOT/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
 (ROOT/'development_cases.json').write_text(json.dumps(development,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'authored_evaluation_situations':len(cases),'development_situations':len(development),'human_participants':0}))
