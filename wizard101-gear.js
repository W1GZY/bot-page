const gearBuilderOnly=!!(document.body&&document.body.dataset.gearPage==='builder');
function urlParamsIndicateBuilder(params){
  const viewParam=(params.get('view')||'').toLowerCase();
  return viewParam==='gear-builder'||viewParam==='gear builder'||viewParam==='5'||viewParam==='capplan'||['pins','pet','talents','mount','capFocus'].some(key=>params.has(key));
}
const initialUrlParams=new URLSearchParams(window.location.search);
const redirectToGearBuilder=!gearBuilderOnly&&urlParamsIndicateBuilder(initialUrlParams);
if(redirectToGearBuilder){
  const target=new URL('wizard101-gear-builder.html',window.location.href);
  target.search=window.location.search;
  target.hash=window.location.hash;
  window.location.replace(target.toString());
}
// Ungeared base stats come from the generated baseStats table below.
const schools=[
  {name:'Fire',old:'Tense Abomination',new:'Towering Sinek',row:0,side:'left',hp180:[942,1279,1218],hp190:[970,1317,1255]},
  {name:'Death',old:'Scary Abomination',new:'Unstoppable Sinek',row:0,side:'right',hp180:[927,1306,1192],hp190:[1023,1438,1313]},
  {name:'Ice',old:'Chilling Abomination',new:'Mountainous Sinek',row:1,side:'left',hp180:[1173,1647,1449],hp190:[1229,1722,1518]},
  {name:'Life',old:'Sanguine Abomination',new:'Megafaunal Sinek',row:1,side:'right',hp180:[1240,1684,1604],hp190:[1538,2089,1990]},
  {name:'Storm',old:'Shocking Abomination',new:'Thunderous Sinek',row:2,side:'left',hp180:[843,1183,1049],hp190:[947,1330,1179]},
  {name:'Myth',old:'Mythic Abomination',new:'Epic Sinek',row:2,side:'right',hp180:[1045,1538,1355],hp190:[999,1470,1296]},
  {name:'Balance',old:'Doomed Abomination',new:'Rumbling Sinek',row:3,side:'left',hp180:[1123,1525,1453],hp190:[1245,1690,1611]}
];
const slots=['Hat','Robe','Boots','Wand','Athame','Amulet','Ring','Deck'];
// Horizontal card borders in the two original 2560px charts (9 borders = 8 cards).
const cardCenters={
 180:{
  Fire:[144,270,399,528,663,812,967,1123,1258],Death:[1330,1456,1587,1714,1849,1982,2132,2291,2421],
  Ice:[152,275,406,535,671,805,956,1117,1248],Life:[1323,1444,1575,1701,1837,1985,2134,2294,2424],
  Storm:[157,283,416,545,683,816,967,1129,1262],Myth:[1328,1453,1587,1714,1852,1987,2138,2300,2435],
  Balance:[140,260,377,495,625,751,893,1045,1168]
 },
 190:{
  Fire:[152,281,410,538,675,809,975,1129,1259],Death:[1318,1444,1573,1703,1837,1986,2140,2296,2427],
  Ice:[155,279,407,536,670,818,971,1127,1257],Life:[1323,1449,1578,1705,1841,1989,2142,2296,2427],
  Storm:[156,282,412,543,681,823,973,1128,1258],Myth:[1330,1459,1584,1716,1855,1993,2146,2304,2438],
  Balance:[142,271,400,530,668,806,957,1111,1244]
 }
};
const rowBounds={Fire:[141,556],Death:[141,556],Ice:[578,976],Life:[578,976],Storm:[1028,1426],Myth:[1028,1426],Balance:[1474,1866]};
// Item-card rows, in printed order. School-specific critical/damage are combined
// with universal critical/damage where printed (wand critical/damage; athame/ring damage).
const statKeys={
  Hat:['HP','Power pip chance %','Block rating','Accuracy %','Pierce','Critical rating','Damage','Resist'],
  Robe:['HP','Power pip chance %','Block rating','Resist','Accuracy %','Pierce','Critical rating','Damage'],
  Boots:['HP','Power pip chance %','Block rating','Accuracy %','Pierce','Critical rating','Damage','Resist'],
  Athame:['HP','Mana','Power pip chance %','Block rating','Damage','Damage'],
  Amulet:['Block rating','Resist','Pip conversion','HP','Pip conversion'],
  Ring:['HP','Mana','Power pip chance %','Damage','Critical rating','Damage'],
  Deck:['Max spells','Max copies','School copies','Sideboard','HP','Block rating','Critical rating','Starting pips','Archmastery rating']
};
// Entries are read directly from the two source charts; null means a value is
// illegible in the supplied chart, not zero. No socketed-jewel bonuses included.
const gear={
 Fire:[
 [[942,9,106,6,9,213,38,10],[970,9,121,8,9,243,41,10]],
 [[1279,7,132,17,8,12,147,26],[1317,7,150,18,12,12,166,28]],
 [[1218,8,164,4,9,166,46,11],[1255,8,186,6,10,189,49,12]],
 [[99,83,13,1,19,12,262,83,3],[112,94,14,1,20,12,283,94,3]],
 [[1126,174,17,100,17,11],[1161,174,17,114,18,12]],
 [[90,7,105,489,105],[102,7,114,504,114]],
 [[538,144,18,11,131,7],[554,144,18,11,149,8]],
 [[64,4,6,36,147,97,99,1,58],[64,4,6,36,152,110,113,1,61]]
 ],
 Death:[
 [[927,9,110,5,8,202,39,14],[1023,9,122,5,8,230,40,14]],
 [[1306,8,139,20,8,9,132,28],[1438,8,153,22,8,9,151,29]],
 [[1192,8,174,3,8,152,46,14],[1313,8,191,3,9,172,47,14]],
 [[104,77,12,1,18,10,262,77,3],[115,87,12,1,18,12,283,87,3]],
 [[1138,174,16,103,17,11],[1254,174,16,113,17,11]],
 [[95,8,105,512,105],[105,9,114,564,114]],
 [[565,144,19,13,116,9],[621,144,19,13,132,9]],
 [[64,4,6,36,145,102,88,1,58],[64,4,6,36,161,112,100,1,61]]
 ],
 Ice:[
 [[1173,9,130,5,4,154,33,14],[1229,9,152,6,5,161,35,16]],
 [[1647,7,165,21,8,6,97,26],[1722,7,193,23,9,6,101,28]],
 [[1449,8,208,3,6,124,40,14],[1518,8,243,5,7,130,43,16]],
 [[122,65,12,1,17,8,262,65,3],[143,68,12,1,18,9,283,68,3]],
 [[1404,174,16,120,13,9],[1470,174,16,140,14,10]],
 [[106,10,105,609,105],[124,10,114,637,114]],
 [[670,144,19,11,85,7],[701,144,19,11,89,8]],
 [[64,4,6,36,184,119,62,1,58],[64,4,6,36,192,139,65,1,61]]
 ],
 Life:[
 [[1240,11,115,5,6,174,33,10],[1538,11,131,5,7,188,37,11]],
 [[1684,8,146,18,7,7,116,28],[2089,8,166,20,7,8,125,32]],
 [[1604,8,185,3,7,139,38,12],[1990,8,211,3,8,151,42,12]],
 [[107,70,11,1,16,8,262,70,3],[121,76,12,1,18,10,283,76,3]],
 [[1484,174,16,106,14,10],[1841,174,16,121,15,10]],
 [[94,7,105,644,105],[107,8,114,799,114]],
 [[709,144,20,10,96,7],[879,144,20,11,104,7]],
 [[64,4,6,36,194,104,77,1,58],[64,4,6,36,240,118,83,1,61]]
 ],
 Storm:[
 [[843,9,81,6,7,244,38,7],[947,9,84,9,8,285,40,8]],
 [[1183,7,105,17,10,9,165,28],[1330,7,111,18,13,9,193,30]],
 [[1049,8,129,5,7,192,43,11],[1179,8,134,7,8,224,46,12]],
 [[77,91,13,1,19,10,262,91,4],[81,106,14,1,20,12,283,106,4]],
 [[1040,174,17,78,16,11],[1169,174,17,82,17,12]],
 [[69,6,105,479,105],[72,7,114,537,114]],
 [[468,144,18,12,144,8],[526,144,18,13,168,9]],
 [[64,4,6,36,119,70,116,1,58],[64,4,6,36,134,72,136,1,61]]
 ],
 Myth:[
 [[1045,9,91,6,10,210,38,12],[999,9,99,6,11,231,38,12]],
 [[1538,7,118,19,9,11,138,28],[1470,7,129,19,9,11,152,28]],
 [[1355,8,144,5,11,161,47,14],[1296,8,156,5,12,177,45,12]],
 [[88,84,12,1,18,14,262,84,3],[95,92,12,1,18,16,283,92,3]],
 [[1347,174,16,88,17,11],[1288,174,16,95,16,11]],
 [[79,9,105,588,105],[85,9,114,563,114]],
 [[614,144,19,12,116,8],[588,144,19,12,128,8]],
 [[64,4,6,36,171,84,95,1,58],[64,4,6,36,164,91,105,1,61]]
 ],
 Balance:[
 [[1123,11,108,5,8,208,36,12],[1245,11,121,5,8,234,39,12]],
 [[1525,8,136,19,8,7,136,27],[1690,8,153,20,8,8,153,28]],
 [[1453,8,169,3,8,153,43,12],[1611,8,190,3,9,172,46,12]],
 [[102,78,13,1,19,11,262,78,3],[115,88,14,1,20,12,283,88,3]],
 [[1344,174,16,101,15,10],[1491,174,16,114,16,11]],
 [[91,7,105,584,105],[103,8,114,647,114]],
 [[641,144,19,11,116,8],[711,144,19,12,131,8]],
 [[64,4,6,36,176,99,96,1,58],[64,4,6,36,195,111,108,1,61]]
 ]
};
const sakuraGear=window.SAKURA_GEAR||{};
const hanamiGear=window.HANAMI_GEAR||{};
const ghastlyGear=window.GHASTLY_GEAR||{};
const pin180Gear=window.PIN_180_GEAR||{};
const sets190=[
  {key:'sakura',label:'Sakura 190',short:'Sakura',gear:sakuraGear},
  {key:'hanami',label:'Hanami 190',short:'Hanami',gear:hanamiGear}
];
const allSetLabels=['180','190','Sakura','Hanami','Ghastly'];
const fullSetLabels=['180 Darkmoor','190 Ahamarra','Sakura 190','Hanami 190','Ghastly 180'];
// Optional 180 piece pins. They are offered in the Gear Builder lock menus
// only and are never chosen automatically by the optimiser.
const altPickDefs=[
  {pick:5,key:'queens',label:"Queen's Guard",pinLabel:"180 Queen's Guard",slots:['Hat','Robe','Boots','Wand']},
  {pick:6,key:'fitzhume',label:"Fitzhume's robe",pinLabel:"180 Fitzhume's robe",slots:['Robe']},
  {pick:7,key:'scalpel',label:'Monstrous Scalpel',pinLabel:'180 Monstrous Scalpel',slots:['Athame']}
];
const altPickByIndex=Object.fromEntries(altPickDefs.map(def=>[def.pick,def]));
function altGearItem(school,piece,pick){
  const def=altPickByIndex[pick];
  if(!def)return null;
  return ((pin180Gear[def.key]||{})[school]||{})[piece]||null;
}
const setSocketLayouts=[
  {Hat:[],Robe:[],Boots:[],Wand:['Square'],Athame:['Tear','Circle','Circle','Square'],Amulet:['Triangle','Circle'],Ring:['Tear','Circle','Square'],Deck:['Circle']},
  {Hat:[],Robe:[],Boots:[],Wand:['Square'],Athame:['Tear','Circle','Circle','Square'],Amulet:['Triangle','Circle'],Ring:['Tear','Circle','Square'],Deck:['Circle']},
  {Hat:[],Robe:[],Boots:[],Wand:['Triangle'],Athame:['Triangle','Tear','Circle','Square'],Amulet:['Triangle','Square'],Ring:['Triangle','Tear','Square'],Deck:['Triangle']},
  {Hat:[],Robe:[],Boots:[],Wand:['Square'],Athame:['Triangle','Circle','Circle','Square'],Amulet:['Triangle','Circle'],Ring:['Tear','Circle','Square'],Deck:['Circle']},
  {Hat:[],Robe:[],Boots:[],Wand:['Square'],Athame:['Tear','Circle','Circle','Square'],Amulet:['Triangle','Circle'],Ring:['Tear','Circle','Square'],Deck:['Circle']},
  {Hat:[],Robe:[],Boots:[],Wand:['Square']},
  {Robe:[]},
  {Athame:['Triangle','Circle','Circle','Square']}
];
const jewelDamageBySchool={Storm:13,Ice:11};
const PIERCE_JEWEL=6;
const MOUNT_PIERCE=2;
const petBaseStats={S:255,I:250,A:260,W:260,P:250};
// Top attribute-boosting talents. These are the only selfish talents that can
// improve a damage, pierce or resist cap build.
const petSelfishDefs={
  mighty:{name:()=> 'Mighty',stats:{S:65}},
  thinkin:{name:()=> "Thinkin' Cap",stats:{W:65}},
  cautious:{name:()=> 'Cautious',stats:{S:25,W:40}},
  tenacious:{name:()=> 'Tenacious',stats:{S:50}},
  crafty:{name:()=> 'Crafty',stats:{W:50}},
  vigilant:{name:()=> 'Vigilant',stats:{S:25,W:25}},
  vigorous:{name:()=> 'Vigorous',stats:{S:25,P:40}},
  powerful:{name:()=> 'Powerful',stats:{P:65}},
  bestOfShow:{name:()=> 'Best of Show',stats:{S:40,I:25}},
  relentless:{name:()=> 'Relentless',stats:{A:65}},
  unshakeable:{name:()=> 'Unshakeable',stats:{S:40,A:25}},
  tireless:{name:()=> 'Tireless',stats:{S:25,A:25}},
  durable:{name:()=> 'Durable',stats:{A:50}},
  steadfast:{name:()=> 'Steadfast',stats:{A:40}}
};
const petTalentDefs=[
  {key:'dealer',name:s=>s.name==='Life'?'Life-Bringer':`${s.name}-Dealer`,dmgCoeff:3,pierceCoeff:0},
  {key:'giver',name:s=>`${s.name}-Giver`,dmgCoeff:2,pierceCoeff:0},
  {key:'painGiver',name:()=> 'Pain-Giver',dmgCoeff:2,pierceCoeff:0},
  {key:'painBringer',name:()=> 'Pain-Bringer',dmgCoeff:1,pierceCoeff:0},
  {key:'boon',name:s=>`${s.name}-Boon`,dmgCoeff:1,pierceCoeff:0},
  {key:'breaker',name:()=> 'Armor Breaker',dmgCoeff:0,pierceCoeff:5},
  {key:'piercer',name:()=> 'Armor Piercer',dmgCoeff:0,pierceCoeff:3},
  {key:'proof',name:()=> 'Spell-Proof',dmgCoeff:0,pierceCoeff:0,proof:true},
  {key:'defying',name:()=> 'Spell-Defying',dmgCoeff:0,pierceCoeff:0,defying:true}
];
const petTalentByKey=Object.fromEntries(petTalentDefs.map(def=>[def.key,def]));
const petPresetDefs=[
  {key:'auto',label:'Auto-pick best pet'},
  {key:'custom',label:'Custom (pick talents below)'},
  {key:'none',label:'No pet'},
  {key:'quint-damage',label:'Quint damage + Mighty',talents:['dealer','giver','painGiver','painBringer','boon'],mighty:true},
  {key:'quad-breaker',label:'Quad damage + Armor Breaker + Mighty',talents:['dealer','giver','painGiver','painBringer','breaker'],mighty:true},
  {key:'quad-proof',label:'Quad damage + Spell-Proof + Mighty',talents:['dealer','giver','painGiver','painBringer','proof'],mighty:true},
  {key:'triple-breaker-proof',label:'Triple damage + Armor Breaker + Spell-Proof + Mighty',talents:['dealer','giver','painGiver','breaker','proof'],mighty:true},
  {key:'triple-double',label:'Triple damage + double resist + Mighty',talents:['dealer','giver','painGiver','proof','defying'],mighty:true},
  {key:'triple-pierce',label:'Triple damage + double pierce + Mighty',talents:['dealer','giver','painGiver','breaker','piercer'],mighty:true},
  {key:'pierce-resist',label:'Damage + double pierce + Spell-Proof + Mighty',talents:['dealer','giver','breaker','piercer','proof'],mighty:true},
  {key:'max-pierce',label:'Max pierce + Dealer + 3 selfish',keys:['mighty','relentless','unshakeable','dealer','breaker','piercer']}
];
const petTalentGroups=[
  {label:'Attribute talents',keys:Object.keys(petSelfishDefs)},
  {label:'Damage talents',keys:['dealer','giver','painGiver','painBringer','boon']},
  {label:'Pierce talents',keys:['breaker','piercer']},
  {label:'Resist talents',keys:['proof','defying']}
];
const petSlotLabels=['Talent 1','Talent 2','Talent 3','Talent 4','Talent 5','Pet jewel'];
const customPetKeysBySchool={};
const lastRenderedPetKeys={};
let lastCustomPetKeys=null;
const gearLocksBySchool={};
let gearCompareOpen=false;
let kpiSnapshot=null;
function gearLocksFor(s){
  if(!gearLocksBySchool[s.name])gearLocksBySchool[s.name]=Array(slots.length).fill(-1);
  return gearLocksBySchool[s.name];
}
function petKeysForPreset(def){
  if(!def)return [];
  if(def.keys)return def.keys.slice();
  if(def.key==='none')return [];
  return [...(def.mighty?['mighty']:[]),...(def.talents||[])];
}
function padPetKeys(keys){
  const out=(keys||[]).slice(0,petSlotLabels.length);
  while(out.length<petSlotLabels.length)out.push('');
  return out;
}
const mountPresetDefs=[
  {key:'auto',label:'Auto-pick best mount'},
  {key:'none',label:'No mount'},
  {key:'damage',label:'Damage mount (+3, Balance +2)'},
  {key:'pierce',label:'Pierce mount (+2)'}
];
function mountOptionsFor(s){
  const damage=s.name==='Balance'?2:3;
  return [
    {key:'none',label:'No mount',damage:0,pierce:0},
    {key:'damage',label:s.name==='Balance'?'Balance Ghulture (+2 damage)':`${s.name} Ghulture (+3 damage)`,damage,pierce:0},
    {key:'pierce',label:'Vulpine Avenger (+2 pierce)',damage:0,pierce:MOUNT_PIERCE}
  ];
}
const images=[new Image(),new Image()];
if(!gearBuilderOnly){
  images[0].src='assets/wizard101/gear-180.jpg?v=06fd0684';images[1].src='assets/wizard101/gear-190.jpg?v=ffb98019';
}
let school=0,slot=0,view=gearBuilderOnly?5:0,set190Index=0;
const EMOJI_BASE='assets/wizard101/emojis/';
const SCHOOL_EMOJI_FILES={Fire:'fire.png',Ice:'ice.png',Storm:'storm.png',Myth:'myth.png',Life:'life.png',Death:'death.png',Balance:'balance.png'};
const SLOT_EMOJI={Hat:'🎩',Robe:'👘',Boots:'🥾',Wand:'🪄',Athame:'🗡️',Amulet:'📿',Ring:'💍',Deck:'🃏'};
const VIEW_EMOJI={'Piece comparison':'🔍','190 Sets':'🧥','Full set overview':'📊','Build a set':'🛠️','Stat caps':'🎯'};
function statEmojiInfo(label){
  const raw=String(label||'').replace(/ %$/,'').trim();
  let clean=raw;
  for(const sc of schools){
    const prefix=sc.name+' ';
    if(clean.toLowerCase().startsWith(prefix.toLowerCase())){clean=clean.slice(prefix.length);break;}
  }
  const low=clean.toLowerCase();
  if(!low)return null;
  if(low.includes('outgoing'))return {char:'💚'};
  if(low.includes('pip cons')||low.includes('pip conv'))return {file:'stat-pip-conserve.png'};
  if(low.includes('power pip')||low.includes('pip chance')||low.includes('starting pip')||low.includes('pips / power'))return {file:'stat-pip.png'};
  if(low.includes('damage'))return {file:'stat-damage.png'};
  if(low.includes('pierce'))return {file:'stat-pierce.png'};
  if(low.includes('resist'))return {file:'stat-resist.png'};
  if(low.includes('accuracy'))return {file:'stat-accuracy.png'};
  if(low.includes('critical')||low==='crit')return {file:'stat-critical.png'};
  if(low.includes('block'))return {file:'stat-block.png'};
  if(low==='hp'||low.includes('health'))return {file:'stat-health.png'};
  if(low.includes('mana'))return {file:'stat-mana.png'};
  if(low.includes('shadow'))return {char:'🌑'};
  if(low.includes('archmastery'))return {char:'🔮'};
  if(low.includes('max spell'))return {char:'📚'};
  if(low.includes('max cop'))return {char:'📋'};
  if(low.includes('school cop'))return {char:'🎓'};
  if(low.includes('sideboard'))return {char:'🗂️'};
  return null;
}
function labelEmojiInfo(label){
  const text=String(label||'');
  if(text==='Best pet (damage / pierce)'||text==='Pet')return {char:'🐾'};
  if(text==='Missing'||text==='Missing / Surplus')return {char:'🎯'};
  const stat=statEmojiInfo(text);
  if(stat)return stat;
  const piece=text.split(' ')[0];
  if(SLOT_EMOJI[piece])return {char:SLOT_EMOJI[piece]};
  if(text==='Pet talents'||text==='Pet build')return {char:'🐾'};
  if(text==='Mount')return {char:'🐎'};
  if(text==='Jewels')return {char:'💎'};
  if(text==='Gear')return {char:'🛡️'};
  return null;
}
function makeEmojiIcon(info){
  if(!info||(!info.file&&!info.char))return null;
  const icon=document.createElement('span');icon.className='gear-emoji';icon.setAttribute('aria-hidden','true');
  if(info.file){
    const img=document.createElement('img');img.src=EMOJI_BASE+info.file+'?v=1';img.alt='';img.width=18;img.height=18;img.decoding='async';icon.append(img);
  }else icon.textContent=info.char;
  return icon;
}
function setIconLabel(el,text,info){
  el.replaceChildren();
  const icon=makeEmojiIcon(info);
  if(icon)el.append(icon);
  el.append(document.createTextNode(text));
}
function setStatLabel(el,text){setIconLabel(el,text,statEmojiInfo(text));}
function setSchoolLabel(el,name,text=name){setIconLabel(el,text,{file:SCHOOL_EMOJI_FILES[name]});}
function setSlotLabel(el,piece,text=piece){setIconLabel(el,text,{char:SLOT_EMOJI[piece]});}
function setGapLabel(el,result){
  el.replaceChildren();
  const parts=[];
  if(result.need.Damage>0)parts.push([`${fmtNum(result.need.Damage)}% damage`,statEmojiInfo('Damage')]);
  if(result.need.Pierce>0)parts.push([`${fmtNum(result.need.Pierce)}% pierce`,statEmojiInfo('Pierce')]);
  if(!parts.length){el.textContent='Both caps hit';return;}
  parts.forEach(([text,info],i)=>{
    if(i)el.append(document.createTextNode(' + '));
    const icon=makeEmojiIcon(info);
    if(icon)el.append(icon);
    el.append(document.createTextNode(text));
  });
}

function tabs(id,items,onClick,selected,ariaLabel){
  const host=document.getElementById(id);
  if(ariaLabel)host.setAttribute('aria-label',ariaLabel);
  host.replaceChildren(...items.map((name,i)=>{
    const button=document.createElement('button');button.type='button';button.setAttribute('aria-pressed',String(i===selected));button.onclick=()=>onClick(i);
    const info=id==='schools'?{file:SCHOOL_EMOJI_FILES[name]}:id==='slots'?{char:SLOT_EMOJI[name]}:id==='views'?{char:VIEW_EMOJI[name]}:id==='setPicker'?{char:name.startsWith('Sakura')?'🌸':'🍁'}:null;
    const icon=makeEmojiIcon(info);
    if(icon)button.append(icon);
    button.append(document.createTextNode(name));
    return button;
  }));
}
function draw(canvas,img,s,level){
  const borders=cardCenters[level][s.name];
  const left=borders[slot], right=borders[slot+1];
  const [top,bottom]=rowBounds[s.name];
  const width=right-left, height=bottom-top;
  canvas.height=Math.round(canvas.width*height/width);
  const ctx=canvas.getContext('2d');
  ctx.fillStyle=getComputedStyle(document.documentElement).getPropertyValue('--bg-panel').trim()||'#121215';ctx.fillRect(0,0,canvas.width,canvas.height);
  if(!img.complete||!img.naturalWidth)return;
  ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
  ctx.drawImage(img,left,top,width,height,0,0,canvas.width,canvas.height);
}
function fieldValue(source,field){
  if(!source)return 0;
  if(field==='pierce')return (source.pierce||0)+(source.pierceU||0);
  return source[field]||0;
}
function rowsFor(s,piece){
  const slotIndex=slots.indexOf(piece);
  const [oldStats,newStats]=gear[s.name][slotIndex];
  const sk=(sakuraGear[s.name]||[])[slotIndex]||{};
  const hm=(hanamiGear[s.name]||[])[slotIndex]||{};
  const rd=(ghastlyGear[s.name]||[])[slotIndex]||{};
  const sv=field=>fieldValue(sk,field);
  const hv=field=>fieldValue(hm,field);
  const rv=field=>fieldValue(rd,field);
  const altItems=altPickDefs.map(def=>altGearItem(s.name,piece,def.pick)||{});
  const altField=field=>altItems.map(item=>fieldValue(item,field));
  const altSum=(f1,f2)=>altItems.map(item=>fieldValue(item,f1)+fieldValue(item,f2));
  const row=(label,a,b,c,d,e,alts)=>[label,a,b,c,d,e,...alts];
  const pair=(label,i,field)=>row(label,oldStats[i],newStats[i],sv(field),hv(field),rv(field),altField(field));
  const pairSum=(label,a,b,f1,f2)=>row(label,a,b,sv(f1)+sv(f2),hv(f1)+hv(f2),rv(f1)+rv(f2),altSum(f1,f2));
  if(piece==='Wand'){
    return [
      pair('Block rating',0,'block'),
      pairSum(`${s.name} critical rating (combined)`,oldStats[1]+oldStats[7],newStats[1]+newStats[7],'crit','critU'),
      pairSum(`${s.name} damage (combined)`,oldStats[2]+oldStats[4],newStats[2]+newStats[4],'damage','damageU'),
      pair('Starting power pips',3,'startingPower'),pair('Pierce',5,'pierce'),pair('Pip conversion rating',6,'schoolPip'),pair('Accuracy %',8,'accuracy'),
      row('Universal pip conversion',0,0,sv('univPip'),hv('univPip'),rv('univPip'),altField('univPip')),
      row('Shadow rating',0,0,sv('shadow'),hv('shadow'),rv('shadow'),altField('shadow'))
    ];
  }
  if(piece==='Athame'){
    return [pair('HP',0,'hp'),pair('Mana',1,'mana'),pair('Power pip chance %',2,'ppc'),pair('Block rating',3,'block'),
      pairSum('Damage (combined)',oldStats[4]+oldStats[5],newStats[4]+newStats[5],'damage','damageU'),
      row('Outgoing healing %',0,0,sv('heal'),hv('heal'),rv('heal'),altField('heal'))];
  }
  if(piece==='Ring'){
    return [pair('HP',0,'hp'),pair('Mana',1,'mana'),pair('Power pip chance %',2,'ppc'),
      pairSum('Damage (combined)',oldStats[3]+oldStats[5],newStats[3]+newStats[5],'damage','damageU'),
      pairSum(`${s.name} critical rating`,oldStats[4],newStats[4],'crit','critU'),
      row('Outgoing healing %',0,0,sv('heal'),hv('heal'),rv('heal'),altField('heal'))];
  }
  if(piece==='Amulet'){
    return [pair('Block rating',0,'block'),pair('Resist',1,'resist'),pair(`${s.name} pip conversion`,2,'schoolPip'),pair('HP',3,'hp'),pair('Universal pip conversion',4,'univPip')];
  }
  if(piece==='Deck'){
    return [pair('Max spells',0,'maxSpells'),pair('Max copies',1,'maxCopies'),pair('School copies',2,'schoolCopies'),pair('Sideboard',3,'sideboard'),pair('HP',4,'hp'),
      pair('Block rating',5,'block'),pair(`${s.name} critical rating`,6,'crit'),pair('Starting pips',7,'startingPip'),pair('Archmastery rating',8,'arch'),
      row(`${s.name} pip conversion`,0,0,sv('schoolPip'),hv('schoolPip'),rv('schoolPip'),altField('schoolPip'))];
  }
  const fields={HP:'hp','Power pip chance %':'ppc','Block rating':'block',Resist:'resist','Accuracy %':'accuracy',Pierce:'pierce','Critical rating':'crit',Damage:'damage'};
  const friendly={Damage:`${s.name} damage`,Pierce:`${s.name} pierce`,'Critical rating':`${s.name} critical rating`,'Accuracy %':`${s.name} accuracy %`};
  const rows=statKeys[piece].map((label,i)=>row(friendly[label]||label,oldStats[i],newStats[i],sv(fields[label]),hv(fields[label]),rv(fields[label]),altField(fields[label])));
  rows.push(row('Shadow rating',0,0,sv('shadow'),hv('shadow'),rv('shadow'),altField('shadow')));
  return rows;
}
function pickValue(row,pick){
  const value=row[pick+1];
  return value===undefined?0:value;
}
const overviewStats=[
  ['HP',''],['Mana',''],
  ['Archmastery rating',''],['Shadow rating',''],['Block rating',''],['Resist','%'],
  ['Damage (school + universal)','%'],['Critical rating (school + universal)',''],
  ['Accuracy','%'],['Pierce','%'],
  ['School pip conversion',''],['Universal pip conversion',''],
  ['Power pip chance','%'],['Starting power pips',''],['Outgoing Heal','%'],
  ['Max spells',''],['Max copies',''],['School copies',''],['Sideboard','']
];
function canonicalStat(s,label){
  const name=s.name;
  if(label===`${name} damage (combined)`||label===`${name} damage`||label==='Damage (combined)')return 'Damage (school + universal)';
  if(label===`${name} critical rating (combined)`||label===`${name} critical rating`)return 'Critical rating (school + universal)';
  if(label===`${name} accuracy %`||label==='Accuracy %')return 'Accuracy';
  if(label===`${name} pierce`||label==='Pierce')return 'Pierce';
  if(label===`${name} pip conversion`||label==='Pip conversion rating')return 'School pip conversion';
  if(label==='Power pip chance %')return 'Power pip chance';
  if(label==='Starting pips')return 'Starting power pips';
  if(label==='Shadow rating')return 'Shadow rating';
  if(label==='Outgoing healing %')return 'Outgoing Heal';
  return label;
}
// BEGIN wizard101 stat tables (generated by wizard101-gear-refresh.py)
// Cap values: alert/items.db statcaps; base stats: Wizard404 combined-level-data.
const capData={
  180:{
    Health:[13413,14677,16922,18837,11975,13619,16030],
    Mana:[936,936,936,936,936,936,936],
    Damage:[240,238,217,221,242,241,234],
    Pierce:[71,63,51,55,60,76,63],
    Resist:[70,86,91,75,66,81,78],
    Accuracy:[61,57,57,56,67,63,57],
    Critical:[1238,1134,885,1001,1398,1194,1162],
    Block:[1134,1194,1394,1238,885,1003,1160],
    'Pip Conserve':[1167,1167,1167,1167,1167,1167,1167],
    'Power Pip %':[134,134,134,138,134,134,138],
    Shadow:[222,222,222,222,222,222,222],
    'Outgoing Heal':[107,138,168,168,64,126,149],
    Archmastery:[360,360,360,360,360,360,360]
  },
  190:{
    Health:[13952,15518,17920,20132,12735,14507,17481],
    Mana:[936,936,936,936,936,936,936],
    Damage:[256,244,232,241,260,252,250],
    Pierce:[73,67,54,61,65,80,66],
    Resist:[76,91,98,80,72,82,82],
    Accuracy:[71,57,63,56,79,63,57],
    Critical:[1410,1290,925,1085,1634,1315,1309],
    Block:[1276,1303,1608,1394,921,1079,1293],
    'Pip Conserve':[1261,1261,1261,1261,1261,1261,1261],
    'Power Pip %':[134,134,134,138,134,134,138],
    Shadow:[233,233,233,233,233,233,233],
    'Outgoing Heal':[110,142,173,173,65,129,153],
    Archmastery:[381,381,381,381,381,381,381]
  }
};
// Ungeared base stats per ten-level tier (HP by school; shared mana, power pip %, shadow, archmastery).
const baseStats={
  10:{hp:{Fire:613,Death:692,Ice:779,Life:738,Storm:553,Myth:631,Balance:731},mana:34,powerPip:10,shadow:0,archmastery:0},
  20:{hp:{Fire:833,Death:963,Ice:1089,Life:1049,Storm:723,Myth:862,Balance:1012},mana:56,powerPip:18,shadow:0,archmastery:0},
  30:{hp:{Fire:1053,Death:1233,Ice:1399,Life:1359,Storm:893,Myth:1092,Balance:1292},mana:77,powerPip:25,shadow:0,archmastery:0},
  40:{hp:{Fire:1273,Death:1504,Ice:1709,Life:1670,Storm:1063,Myth:1323,Balance:1573},mana:98,powerPip:33,shadow:0,archmastery:0},
  50:{hp:{Fire:1493,Death:1774,Ice:2019,Life:1980,Storm:1233,Myth:1553,Balance:1853},mana:120,powerPip:40,shadow:0,archmastery:40},
  60:{hp:{Fire:1738,Death:2044,Ice:2329,Life:2280,Storm:1413,Myth:1773,Balance:2123},mana:120,powerPip:40,shadow:0,archmastery:48},
  70:{hp:{Fire:1983,Death:2314,Ice:2639,Life:2580,Storm:1593,Myth:1993,Balance:2393},mana:120,powerPip:40,shadow:0,archmastery:56},
  80:{hp:{Fire:2229,Death:2584,Ice:2949,Life:2880,Storm:1773,Myth:2213,Balance:2663},mana:120,powerPip:40,shadow:0,archmastery:64},
  90:{hp:{Fire:2474,Death:2854,Ice:3259,Life:3180,Storm:1953,Myth:2433,Balance:2933},mana:120,powerPip:40,shadow:45,archmastery:72},
  100:{hp:{Fire:2720,Death:3124,Ice:3569,Life:3480,Storm:2133,Myth:2653,Balance:3203},mana:148,powerPip:40,shadow:50,archmastery:80},
  110:{hp:{Fire:2963,Death:3394,Ice:3879,Life:3780,Storm:2313,Myth:2873,Balance:3473},mana:150,powerPip:40,shadow:55,archmastery:88},
  120:{hp:{Fire:3183,Death:3664,Ice:4189,Life:4080,Storm:2493,Myth:3093,Balance:3753},mana:150,powerPip:40,shadow:60,archmastery:96},
  130:{hp:{Fire:3403,Death:3934,Ice:4499,Life:4380,Storm:2673,Myth:3313,Balance:4033},mana:150,powerPip:40,shadow:65,archmastery:104},
  140:{hp:{Fire:3623,Death:4204,Ice:4809,Life:4680,Storm:2853,Myth:3533,Balance:4313},mana:150,powerPip:40,shadow:70,archmastery:112},
  150:{hp:{Fire:3843,Death:4474,Ice:5119,Life:4980,Storm:3033,Myth:3753,Balance:4593},mana:150,powerPip:40,shadow:75,archmastery:120},
  160:{hp:{Fire:4063,Death:4744,Ice:5429,Life:5280,Storm:3213,Myth:3973,Balance:4873},mana:150,powerPip:40,shadow:80,archmastery:128},
  170:{hp:{Fire:4303,Death:4994,Ice:5699,Life:5580,Storm:3413,Myth:4183,Balance:5133},mana:150,powerPip:40,shadow:85,archmastery:136},
  180:{hp:{Fire:4557,Death:5257,Ice:5982,Life:5697,Storm:3625,Myth:4404,Balance:5407},mana:150,powerPip:40,shadow:90,archmastery:144},
  190:{hp:{Fire:4826,Death:5534,Ice:6279,Life:5816,Storm:3850,Myth:4637,Balance:5696},mana:150,powerPip:40,shadow:95,archmastery:152}
};
const capLevels=Object.keys(capData).map(Number).sort((a,b)=>a-b);
const PREV_CAP=capLevels[capLevels.length-2];
const CURRENT_CAP=capLevels[capLevels.length-1];
// END wizard101 stat tables
const baseSpellAccuracyBySchool={Fire:75,Ice:80,Storm:70,Myth:80,Life:90,Death:85,Balance:85};
function baseSpellAccuracyFor(s){return baseSpellAccuracyBySchool[s&&s.name]||0;}
function baseStatFor(level){
  return baseStats[level]||null;
}
function baseHealthFor(s,level){
  const stats=baseStatFor(level);
  return s&&stats&&stats.hp?(stats.hp[s.name]||0):0;
}
function baseManaFor(level){
  const stats=baseStatFor(level);
  return stats?stats.mana:0;
}
function baseStatDefault(key,level,s){
  if(key==='Health'||key==='HP')return baseHealthFor(s,level);
  const stats=baseStatFor(level)||{};
  if(key==='Power Pip %'||key==='Power pip chance'||key==='Power pip chance %')return stats.powerPip||0;
  if(key==='Shadow'||key==='Shadow rating')return stats.shadow||0;
  if(key==='Archmastery'||key==='Archmastery rating')return stats.archmastery||0;
  return 0;
}
const capDefs=[
  ['Health',''],['Mana',''],['Damage','%'],['Pierce','%'],['Resist','%'],['Accuracy','%'],
  ['Critical',''],['Block',''],['Pip Conserve',''],['Power Pip %','%'],
  ['Shadow',''],['Outgoing Heal','%'],['Archmastery',''],['Pips / Power','']
].map(([label,unit])=>({label,unit,special:label==='Pips / Power'?'pips':''}));
const gearCapKey={
  'HP':'Health','Mana':'Mana','Damage (school + universal)':'Damage','Pierce':'Pierce',
  'Resist':'Resist','Accuracy':'Accuracy','Critical rating (school + universal)':'Critical',
  'Block rating':'Block','School pip conversion':'Pip Conserve','Universal pip conversion':'Pip Conserve',
  'Power pip chance':'Power Pip %','Archmastery rating':'Archmastery','Shadow rating':'Shadow','Outgoing Heal':'Outgoing Heal'
};
const briefLabels={
  Health:'HP',Mana:'Mana',Damage:'DMG',Pierce:'Pierce',Resist:'Resist',Accuracy:'Acc',
  Critical:'Crit',Block:'Block','Pip Conserve':'Pip Conv','Power Pip %':'Power Pip',
  Shadow:'Shadow','Outgoing Heal':'Out Heal',Archmastery:'Arch'
};
const fmtNum=v=>v.toLocaleString('en-US');
const signed=v=>`${v>0?'+':''}${fmtNum(v)}`;
function unitFor(label){
  return label.endsWith(' %')||label.startsWith('Damage')||/damage/.test(label)||label.endsWith('pierce')||label==='Pierce'||label==='Resist'?'%':'';
}
function cellNeedOnly(td,need,unit){
  const span=document.createElement('span');
  if(need>0){span.className='diff need';span.textContent=`Need +${fmtNum(need)}${unit}`;}
  else if(need<0){span.className='diff surplus';span.textContent=`Surplus ${fmtNum(-need)}${unit}`;}
  else {span.className='diff zero';span.textContent='0 needed';}
  td.append(span);
}
function deltaSpan(value,unit,reference){
  const span=document.createElement('span');
  span.className='range diff '+(value>0?'pos':value<0?'neg':'zero');
  span.textContent=`${value>0?'+':''}${fmtNum(value)}${unit} vs ${reference}`;
  return span;
}
function wrapValueNote(main,note){
  const wrap=document.createElement('span');wrap.className='value-note-wrap';
  const mirror=note.cloneNode(true);mirror.classList.add('note-mirror');mirror.setAttribute('aria-hidden','true');
  main.replaceWith(wrap);wrap.append(mirror,main,note);
  return wrap;
}
function appendOkNote(td,text){
  const note=document.createElement('span');note.className='range cap-ok-note';note.textContent=text;
  const main=td.querySelector('.value-main');
  if(main)wrapValueNote(main,note);else td.append(note);
}
function valueCell(tr,value,unit,delta,reference,okNote=''){
  const td=tr.insertCell();
  if(value===null||value===undefined){td.textContent='-';return td;}
  const main=document.createElement('span');main.className='value-main'+(okNote?' cap-ok':'');main.textContent=`${fmtNum(value)}${unit}`;td.append(main);
  if(okNote)appendOkNote(td,okNote);
  if(delta!==null&&delta!==undefined)td.append(deltaSpan(delta,unit,reference));
  return td;
}
function extraNeeded(def,index,base,current){
  const s=schools[index];
  const c0=capData[PREV_CAP][def.label][index],c1=capData[CURRENT_CAP][def.label][index];
  const rise=(c1-baseStatDefault(def.label,CURRENT_CAP,s))-(c0-baseStatDefault(def.label,PREV_CAP,s));
  return rise-(current[def.label]-base[def.label]);
}
function setNeedCell(tr,value,need,unit,title,okNote=''){
  const td=tr.insertCell();
  const main=document.createElement('span');main.className='value-main'+(okNote?' cap-ok':'');main.textContent=`${fmtNum(value)}${unit}`;td.append(main);
  if(okNote)appendOkNote(td,okNote);
  cellNeedOnly(td,need,unit);
  if(title)td.title=title;
  return td;
}
function capGearTotals(s,picks){
  const out=Object.fromEntries(capDefs.filter(d=>!d.special).map(d=>[d.label,0]));
  out.Pips=0;out.Power=0;
  for(let pi=0;pi<slots.length;pi++){
    const pick=picks[pi]||0;
    for(const row of rowsFor(s,slots[pi])){
      const label=row[0];
      if(row[1]===null||row[2]===null)continue;
      const v=pickValue(row,pick);
      if(label==='Starting pips'){out.Pips+=v;continue;}
      if(label==='Starting power pips'){out.Power+=v;continue;}
      const capKey=gearCapKey[canonicalStat(s,label)];
      if(capKey)out[capKey]+=v;
    }
  }
  return out;
}
function fullSetTotals(s){
  const totals=new Map();
  for(const piece of slots){
    for(const [label,a,b,c,d] of rowsFor(s,piece)){
      if(a===null||b===null)continue;
      const key=canonicalStat(s,label);
      const cur=totals.get(key)||[0,0,0,0];
      cur[0]+=a;cur[1]+=b;cur[2]+=c;cur[3]+=d;
      totals.set(key,cur);
    }
  }
  return totals;
}
const mix=Object.fromEntries(schools.map(s=>[s.name,Array(slots.length).fill(0)]));
const autoPicked={};
const bestCache={};
function builderTotals(s){
  const old=new Map(),cur=new Map();
  slots.forEach((piece,pi)=>{
    const pick=mix[s.name][pi]||0;
    for(const row of rowsFor(s,piece)){
      const label=row[0];
      if(row[1]===null||row[2]===null)continue;
      const key=canonicalStat(s,label);
      const add=(map,v)=>map.set(key,(map.get(key)||0)+v);
      add(old,row[1]);add(cur,pickValue(row,pick));
    }
  });
  return {old,cur};
}
function renderSets190(){
  const s=schools[school],piece=slots[slot];
  const selected=sets190[set190Index];
  const item=(selected.gear[s.name]||[])[slots.indexOf(piece)];
  tabs('setPicker',sets190.map(x=>x.label),i=>{set190Index=i;render();},set190Index,'190 set');
  setSchoolLabel(document.getElementById('setsTitle'),s.name,`${s.name} - ${selected.label}`);
  document.getElementById('name').textContent=item?`${item.name} (${s.name} ${piece})`:`${selected.label} ${piece}`;
  const card=document.getElementById('setCard');card.replaceChildren();
  if(item){
    const title=document.createElement('h3');title.textContent=item.name;card.append(title);
    const meta=document.createElement('p');meta.textContent=`${s.name} ${piece} - Level 190 ${selected.short} gear`;card.append(meta);
    if(item.cards.length){
      const heading=document.createElement('h4');heading.textContent='Item Cards';
      const list=document.createElement('ul');
      item.cards.forEach(cardItem=>{
        const li=document.createElement('li');li.textContent=cardItem[1]?`${cardItem[0]} x${cardItem[1]}`:cardItem[0];list.append(li);
      });
      card.append(heading,list);
    }
    if(piece==='Deck'){
      const heading=document.createElement('h4');heading.textContent='Deck Configuration';
      const list=document.createElement('ul');
      [[`Max Spells`,item.maxSpells],[`Max Card Copies`,item.maxCopies],[`Max ${s.name} Card Copies`,item.schoolCopies],[`Max Treasure Cards`,item.sideboard]].forEach(([label,value])=>{
        const li=document.createElement('li');li.textContent=`${label}: ${value}`;list.append(li);
      });
      card.append(heading,list);
    }
  }
  const table=document.getElementById('setTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','180','190','Sakura 190','Hanami 190'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if(i>=3)th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  for(const [label,a,b,c,d] of rowsFor(s,piece)){
    if([a,b,c,d].every(v=>!v))continue;
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';setStatLabel(th,label.replace(/ %$/,''));tr.append(th);
    const unit=unitFor(label);
    valueCell(tr,a,unit);
    valueCell(tr,b,unit);
    valueCell(tr,c,unit,c===null||c===undefined||b===null||b===undefined?null:c-b,'190');
    valueCell(tr,d,unit,d===null||d===undefined||b===null||b===undefined?null:d-b,'190');
  }
}
function renderOverview(){
  const s=schools[school];
  setSchoolLabel(document.getElementById('overviewTitle'),s.name,`${s.name} - full set overview`);
  const table=document.getElementById('overviewTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','180 Darkmoor','190 Ahamarra','Sakura 190','Hanami 190'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if(i>=3)th.className='group-start';hr.append(th);
  });
  const totals=fullSetTotals(s);
  const tbody=table.createTBody();
  for(const [key,unit] of overviewStats){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';setStatLabel(th,key);tr.append(th);
    const [a,b,c,d]=totals.get(key)||[null,null,null,null];
    if(a===null||a===undefined||b===null||b===undefined){
      for(let i=0;i<4;i++)tr.insertCell().textContent='-';
      continue;
    }
    const a180=a+baseStatDefault(key,180,s),b190=b+baseStatDefault(key,190,s),c190=c+baseStatDefault(key,190,s),d190=d+baseStatDefault(key,190,s);
    const pipKey=key==='Power pip chance',accKey=key==='Accuracy';
    const baseAcc=baseSpellAccuracyFor(s);
    const okNoteFor=v=>pipKey&&v>=100?'100% reached':accKey&&v+baseAcc>=100?'100% accuracy':'';
    valueCell(tr,a180,unit,null,null,okNoteFor(a180));
    valueCell(tr,b190,unit,b190-a180,'180',okNoteFor(b190));
    valueCell(tr,c190,unit,c190-b190,'190',okNoteFor(c190));
    valueCell(tr,d190,unit,d190-b190,'190',okNoteFor(d190));
  }
  renderOverviewExtra(s);
}
function renderOverviewExtra(s){
  const table=document.getElementById('overviewExtraTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','Cap rise','190 Ahamarra','Sakura 190','Hanami 190'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if(i>=3)th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  const i=schools.indexOf(s);
  const base=capGearTotals(s,Array(slots.length).fill(0));
  const sets=[
    capGearTotals(s,Array(slots.length).fill(1)),
    capGearTotals(s,Array(slots.length).fill(2)),
    capGearTotals(s,Array(slots.length).fill(3))
  ];
  for(const def of capDefs){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';setStatLabel(th,def.label);tr.append(th);
    if(def.special==='pips'){
      tr.insertCell().textContent='0 / 0';
      for(let si=0;si<3;si++)tr.insertCell().textContent='0 / 0';
      continue;
    }
    const c0=capData[PREV_CAP][def.label][i],c1=capData[CURRENT_CAP][def.label][i];
    const capRise=c1-c0;
    const rise=document.createElement('span');rise.className='value-main';rise.textContent=`${capRise>0?'+':''}${fmtNum(capRise)}${def.unit}`;tr.insertCell().append(rise);
    sets.forEach((g,si)=>{
      const extra=extraNeeded(def,i,base,g);
      const td=tr.insertCell();cellNeedOnly(td,extra,def.unit);
      const total190=g[def.label]+baseStatDefault(def.label,CURRENT_CAP,s),total180=base[def.label]+baseStatDefault(def.label,PREV_CAP,s);
      td.title=`${CURRENT_CAP} cap ${fmtNum(c1)}${def.unit} vs ${PREV_CAP} cap ${fmtNum(c0)}${def.unit}; full-set total ${fmtNum(total190)}${def.unit} vs ${PREV_CAP} total ${fmtNum(total180)}${def.unit}`;
      if(si>=1)td.className='group-start';
    });
  }
}
function renderBuilderBrief(s,g180,gMix){
  const host=document.getElementById('builderBrief');host.replaceChildren();
  const i=schools.indexOf(s);
  const title=document.createElement('strong');setIconLabel(title,`Still needed for ${CURRENT_CAP} caps`,{char:'🎯'});
  const chips=document.createElement('div');chips.className='gear-brief-chips';
  const surplus=[];
  let needed=0;
  for(const def of capDefs){
    if(def.special==='pips')continue;
    const extra=extraNeeded(def,i,g180,gMix);
    if(extra>0){
      needed++;
      const chip=document.createElement('span');chip.className='gear-brief-chip';
      setIconLabel(chip,`+${fmtNum(extra)}${def.unit} ${briefLabels[def.label]||def.label}`,statEmojiInfo(def.label));
      chips.append(chip);
    }else if(extra<0){
      surplus.push(`${fmtNum(-extra)}${def.unit} ${briefLabels[def.label]||def.label}`);
    }
  }
  if(!needed){
    const chip=document.createElement('span');chip.className='gear-brief-chip zero';chip.textContent=`All ${CURRENT_CAP} cap increases covered`;chips.append(chip);
  }
  host.append(title,chips);
  if(surplus.length){
    const note=document.createElement('p');note.className='gear-brief-surplus';note.textContent=`Surplus: ${surplus.join(', ')}`;host.append(note);
  }
}
function bestAutoPicks(s){
  if(bestCache[s.name])return bestCache[s.name];
  const defs=capDefs.filter(d=>!d.special);
  const keys=defs.map(d=>d.label);
  const count=keys.length;
  const i=schools.indexOf(s);
  const capRise=keys.map(k=>(capData[CURRENT_CAP][k][i]-baseStatDefault(k,CURRENT_CAP,s))-(capData[PREV_CAP][k][i]-baseStatDefault(k,PREV_CAP,s)));
  const baseTotals=capGearTotals(s,Array(slots.length).fill(0));
  const base=keys.map(k=>baseTotals[k]);
  const keyIndex=Object.fromEntries(keys.map((k,idx)=>[k,idx]));
  const contributions=slots.map(piece=>{
    const rows=rowsFor(s,piece);
    return allSetLabels.map((_,pick)=>{
      const values=new Array(count).fill(0);
      for(const row of rows){
        if(row[1]===null||row[2]===null)continue;
        const idx=keyIndex[gearCapKey[canonicalStat(s,row[0])]];
        if(idx!==undefined)values[idx]+=pickValue(row,pick);
      }
      return values;
    });
  });
  const sums=new Array(count).fill(0);
  const currentPicks=new Array(slots.length).fill(0);
  let bestScore=null,bestPicks=null;
  const visit=pi=>{
    if(pi===slots.length){
      let dp=0,maxdp=0,resist=0,health=0,all=0;
      for(let j=0;j<count;j++){
        const extra=capRise[j]-(sums[j]-base[j]);
        const missing=extra>0?extra:0;
        const key=keys[j];
        if(key==='Damage'||key==='Pierce'){
          dp+=missing;
          if(missing>maxdp)maxdp=missing;
        }else if(key==='Resist')resist=missing;
        else if(key==='Health')health=missing;
        all+=missing;
      }
      let better=!bestScore;
      if(bestScore){
        if(dp!==bestScore[0])better=dp<bestScore[0];
        else if(maxdp!==bestScore[1])better=maxdp<bestScore[1];
        else if(resist!==bestScore[2])better=resist<bestScore[2];
        else if(health!==bestScore[3])better=health<bestScore[3];
        else if(all!==bestScore[4])better=all<bestScore[4];
      }
      if(better){bestScore=[dp,maxdp,resist,health,all];bestPicks=currentPicks.slice();}
      return;
    }
    for(let pick=0;pick<allSetLabels.length;pick++){
      currentPicks[pi]=pick;
      const add=contributions[pi][pick];
      for(let j=0;j<count;j++)sums[j]+=add[j];
      visit(pi+1);
      for(let j=0;j<count;j++)sums[j]-=add[j];
    }
  };
  visit(0);
  const result={picks:bestPicks,score:bestScore};
  bestCache[s.name]=result;
  return result;
}
const capKeys=capDefs.filter(d=>!d.special).map(d=>d.label);
const capKeyIndex=Object.fromEntries(capKeys.map((key,idx)=>[key,idx]));
const petProfilesBySchool={};
const capPlanStateCache={};
const capPlanResultCache={};
const capPlanPrimary=['Damage','Pierce','Resist','Health'];
const capModeDefs=[
  {key:'total',label:'Closest total'},
  {key:'balanced',label:'Balanced gaps'},
  {key:'damage',label:'Damage cap first'},
  {key:'pierce',label:'Pierce cap first'}
];
const capPlanAllCache={};
function capPlanAllResults(capMode='total'){
  if(!capPlanAllCache[capMode])capPlanAllCache[capMode]=schools.map(s=>({school:s,result:bestCapBuild(s,'auto','auto',null,null,capMode)}));
  return capPlanAllCache[capMode];
}
function capScoreFor(capMode,needDamage,needPierce,needResist,needHealth,rest){
  if(capMode==='balanced')return [Math.max(needDamage,needPierce),needDamage+needPierce,needResist,needHealth,rest];
  if(capMode==='damage')return [needDamage,needDamage+needPierce,needPierce,needResist,needHealth,rest];
  if(capMode==='pierce')return [needPierce,needDamage+needPierce,needDamage,needResist,needHealth,rest];
  return [needDamage+needPierce,Math.max(needDamage,needPierce),needResist,needHealth,rest];
}
function capGapText(result){
  const parts=[];
  if(result.need.Damage>0)parts.push(`${fmtNum(result.need.Damage)}% damage`);
  if(result.need.Pierce>0)parts.push(`${fmtNum(result.need.Pierce)}% pierce`);
  return parts.length?parts.join(' + '):'Both caps hit';
}
function scoreLess(a,b){
  for(let i=0;i<a.length;i++){if(a[i]!==b[i])return a[i]<b[i];}
  return false;
}
function jewelDamageFor(s){
  return jewelDamageBySchool[s.name]||12;
}
function petRawStats(keys){
  const stats={...petBaseStats};
  for(const key of keys){
    const selfish=petSelfishDefs[key];
    if(selfish)for(const [k,v] of Object.entries(selfish.stats))stats[k]+=v;
  }
  const xd=2*stats.S+2*stats.W+stats.P;
  const xa=2*stats.S+2*stats.A+stats.P;
  let damage=0,pierce=0,resist=0;
  for(const key of keys){
    if(petSelfishDefs[key])continue;
    const talent=petTalentByKey[key];
    if(!talent)continue;
    if(talent.dmgCoeff)damage+=Math.round(talent.dmgCoeff/400*xd);
    if(talent.pierceCoeff)pierce+=Math.round(talent.pierceCoeff/2000*xa);
    if(talent.proof)resist+=Math.round(xa/125);
    if(talent.defying)resist+=Math.round(xa/250);
  }
  return {damage,pierce,resist};
}
function petNameFor(s,key){
  const selfish=petSelfishDefs[key];
  if(selfish)return selfish.name();
  const talent=petTalentByKey[key];
  return talent?talent.name(s):key;
}
function petFromKeys(s,keys){
  const raw=petRawStats(keys);
  const names=keys.map(key=>petNameFor(s,key));
  return {...raw,label:names.length?names.join(' + '):'No pet talents',talents:names,mighty:keys.includes('mighty'),keys:keys.slice()};
}
function petContribution(s,def){
  if(def.key==='none')return {damage:0,pierce:0,resist:0,label:'No pet',talents:[],mighty:false};
  return petFromKeys(s,petKeysForPreset(def));
}
// The damage/pierce frontier for a 6-talent pet (5 manifested + 1 jewel):
// 33/0, 29/4, 25/6 and 11/7. Values are derived from the in-game formulas.
const petAutoProfileKeys=[
  ['mighty','dealer','giver','painGiver','painBringer','boon'],
  ['mighty','dealer','giver','painGiver','painBringer','breaker'],
  ['mighty','dealer','giver','painGiver','breaker','piercer'],
  ['mighty','relentless','unshakeable','dealer','breaker','piercer']
];
function buildPetProfiles(s){
  if(petProfilesBySchool[s.name])return petProfilesBySchool[s.name];
  const frontier=petAutoProfileKeys.map(keys=>petFromKeys(s,keys));
  petProfilesBySchool[s.name]=frontier;
  return frontier;
}
function buildCapGearStates(s,locks=null){
  const stateKey=locks?`${s.name}|${locks.join(',')}`:s.name;
  if(capPlanStateCache[stateKey])return capPlanStateCache[stateKey];
  const keys=capKeys;
  const count=keys.length;
  const i=schools.indexOf(s);
  const caps=keys.map(key=>capData[CURRENT_CAP][key][i]-baseStatDefault(key,CURRENT_CAP,s));
  const pickCount=allSetLabels.length+altPickDefs.length;
  const contributions=slots.map(piece=>Array.from({length:pickCount},(_,pick)=>{
    const values=new Array(count).fill(0);
    for(const row of rowsFor(s,piece)){
      if(row[1]===null||row[2]===null)continue;
      const capKey=gearCapKey[canonicalStat(s,row[0])];
      const idx=capKey===undefined?undefined:capKeyIndex[capKey];
      if(idx===undefined)continue;
      values[idx]+=pickValue(row,pick);
    }
    const shapes=setSocketLayouts[pick][piece]||[];
    return {values,circles:shapes.filter(shape=>shape==='Circle').length};
  }));
  const map=new Map();
  const sums=new Array(count).fill(0);
  const picks=new Array(slots.length).fill(0);
  let circleSum=0;
  const damageIdx=capKeyIndex.Damage,pierceIdx=capKeyIndex.Pierce,resistIdx=capKeyIndex.Resist,healthIdx=capKeyIndex.Health;
  const otherIdxs=keys.map((_,idx)=>idx).filter(idx=>![damageIdx,pierceIdx,resistIdx,healthIdx].includes(idx));
  const visit=pi=>{
    if(pi===slots.length){
      const damage=sums[damageIdx],pierce=sums[pierceIdx],resist=sums[resistIdx],health=sums[healthIdx];
      let rest=0;
      for(const idx of otherIdxs){
        const missing=caps[idx]-sums[idx];
        if(missing>0)rest+=missing;
      }
      const key=`${damage},${pierce},${resist},${circleSum}`;
      const prev=map.get(key);
      if(!prev||health>prev.health||(health===prev.health&&rest<prev.rest)){
        map.set(key,{damage,pierce,resist,health,circles:circleSum,picks:picks.slice(),rest,totals:sums.slice()});
      }
      return;
    }
    const locked=locks&&locks[pi]>=0?locks[pi]:-1;
    const first=locked>=0?locked:0,last=locked>=0?locked:allSetLabels.length-1;
    for(let pick=first;pick<=last;pick++){
      picks[pi]=pick;
      const contribution=contributions[pi][pick];
      for(let j=0;j<count;j++)sums[j]+=contribution.values[j];
      circleSum+=contribution.circles;
      visit(pi+1);
      circleSum-=contribution.circles;
      for(let j=0;j<count;j++)sums[j]-=contribution.values[j];
    }
  };
  visit(0);
  const states=[...map.values()];
  capPlanStateCache[stateKey]=states;
  return states;
}
function bestCapBuild(s,presetKey,mountKey='auto',customKeys=null,locks=null,capMode='total'){
  const custom=presetKey==='custom';
  const cleanCustom=custom?(customKeys||[]).filter(Boolean):null;
  const lockKey=locks?locks.join(','):'';
  const cacheKey=(custom?`${s.name}|custom|${cleanCustom.join('+')}|${mountKey}`:`${s.name}|${presetKey}|${mountKey}`)+`|${lockKey}|${capMode}`;
  if(capPlanResultCache[cacheKey])return capPlanResultCache[cacheKey];
  const states=buildCapGearStates(s,locks);
  const i=schools.indexOf(s);
  const caps=Object.fromEntries(capKeys.map(key=>[key,capData[CURRENT_CAP][key][i]]));
  const jewelDamage=jewelDamageFor(s);
  const preset=petPresetDefs.find(def=>def.key===presetKey)||petPresetDefs[0];
  const petOptions=preset.key==='auto'?buildPetProfiles(s):preset.key==='custom'?[petFromKeys(s,cleanCustom)]:[petContribution(s,preset)];
  const allMounts=mountOptionsFor(s);
  const mountOptions=mountKey==='auto'||!mountKey?allMounts:(allMounts.filter(m=>m.key===mountKey).length?allMounts.filter(m=>m.key===mountKey):allMounts);
  let best=null;
  for(const st of states){
    for(let d=0;d<=st.circles;d++){
      const pierceCount=st.circles-d;
      const gearDamage=st.damage+d*jewelDamage;
      const gearPierce=st.pierce+pierceCount*PIERCE_JEWEL;
      for(const pet of petOptions){
        for(const mount of mountOptions){
          const totalDamage=gearDamage+pet.damage+mount.damage;
          const totalPierce=gearPierce+pet.pierce+mount.pierce;
          const totalResist=st.resist+pet.resist;
          const totalHealth=st.health+baseHealthFor(s,CURRENT_CAP);
          const needDamage=Math.max(0,caps.Damage-totalDamage);
          const needPierce=Math.max(0,caps.Pierce-totalPierce);
          const needResist=Math.max(0,caps.Resist-totalResist);
          const needHealth=Math.max(0,caps.Health-totalHealth);
          const score=capScoreFor(capMode,needDamage,needPierce,needResist,needHealth,st.rest);
          if(best&&!scoreLess(score,best.score))continue;
          const gearTotals=Object.fromEntries(capKeys.map((key,idx)=>[key,st.totals[idx]]));
          const jewelTotals={Damage:d*jewelDamage,Pierce:pierceCount*PIERCE_JEWEL,Resist:0,Health:0};
          const petTotals={Damage:pet.damage,Pierce:pet.pierce,Resist:pet.resist};
          const mountTotals={Damage:mount.damage,Pierce:mount.pierce,Resist:0,Health:0};
          best={
            score,presetKey:preset.key,picks:st.picks.slice(),
            jewel:{damage:d,pierce:pierceCount,circles:st.circles,jewelDamage,jewelPierce:PIERCE_JEWEL},
            pet:{...pet},mount:{...mount},gearTotals,jewelTotals,petTotals,mountTotals,
            totals:{Damage:totalDamage,Pierce:totalPierce,Resist:totalResist,Health:totalHealth},
            need:{Damage:needDamage,Pierce:needPierce,Resist:needResist,Health:needHealth},caps
          };
        }
      }
    }
  }
  capPlanResultCache[cacheKey]=best;
  return best;
}
function renderBuilder(){
  const s=schools[school];
  setSchoolLabel(document.getElementById('builderTitle'),s.name,`${s.name} - build a set`);
  const best=bestAutoPicks(s);
  if(!autoPicked[s.name]){
    mix[s.name]=best.picks.slice();
    autoPicked[s.name]=true;
  }
  const current=mix[s.name];
  const uniform=current.every(v=>v===current[0])?current[0]:-1;
  const presets=[['all180',0],['all190',1],['allSakura',2],['allHanami',3],['allGhastly',4]];
  presets.forEach(([id,pick])=>{
    const button=document.getElementById(id);if(button)button.setAttribute('aria-pressed',String(uniform===pick));
  });
  const autoButton=document.getElementById('autoBest');
  if(autoButton)autoButton.setAttribute('aria-pressed',String(current.every((v,pi)=>v===best.picks[pi])));
  const picker=document.getElementById('piecePicker');picker.replaceChildren();
  slots.forEach((piece,pi)=>{
    const pick=current[pi]||0;
    const chosenName=pickItemName(s,pi,pick,piece);
    const row=document.createElement('div');row.className='gear-pick';
    const head=document.createElement('div');head.className='gear-pick-head';
    const slotLabel=document.createElement('span');slotLabel.className='gear-slot-label';setSlotLabel(slotLabel,piece);
    const name=document.createElement('span');name.className='gear-pick-name';name.textContent=chosenName;name.title=chosenName;
    head.append(slotLabel,name);
    const levels=document.createElement('div');levels.className='gear-levels';
    allSetLabels.forEach((label,li)=>{
      const button=document.createElement('button');button.type='button';button.textContent=label;
      button.setAttribute('aria-pressed',String(pick===li));
      button.setAttribute('aria-label',`${s.name} ${piece} ${fullSetLabels[li]||label}`);
      button.onclick=()=>{mix[s.name][pi]=li;renderBuilder();};
      levels.append(button);
    });
    row.append(head,levels);picker.append(row);
  });
  const g180=capGearTotals(s,Array(slots.length).fill(0));
  const gMix=capGearTotals(s,current);
  const summary=document.getElementById('builderSummary');summary.replaceChildren();
  [['Health','Health',''],['Damage','Damage','%'],['Critical','Critical',''],['Block','Block',''],['Resist','Resist','%']].forEach(([label,key,unit])=>{
    const card=document.createElement('div');card.className='gear-kpi';
    const caption=document.createElement('span');caption.className='gear-kpi-label';setStatLabel(caption,label);
    const value=document.createElement('strong');value.className='gear-kpi-value';value.textContent=`${fmtNum(gMix[key])}${unit}`;
    const delta=gMix[key]-g180[key];
    const change=document.createElement('span');change.className='gear-kpi-delta diff '+(delta>0?'pos':delta<0?'neg':'zero');
    change.textContent=`${delta>0?'+':''}${fmtNum(delta)}${unit} vs 180`;
    card.append(caption,value,change);summary.append(card);
  });
  renderBuilderBrief(s,g180,gMix);
  const table=document.getElementById('builderTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','180','Your mix','Change',`${CURRENT_CAP} cap`,'Extra needed*'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if(i===2||i===4)th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  const i=schools.indexOf(s);
  for(const def of capDefs){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';setStatLabel(th,def.label);tr.append(th);
    if(def.special==='pips'){
      tr.insertCell().textContent=`${g180.Pips} / ${g180.Power}`;
      tr.insertCell().textContent=`${gMix.Pips} / ${gMix.Power}`;
      tr.insertCell().textContent=`${signed(gMix.Pips-g180.Pips)} / ${signed(gMix.Power-g180.Power)}`;
      tr.insertCell().textContent='+1 / +1';
      const td=tr.insertCell();cellNeedOnly(td,0,'');
      continue;
    }
    const c0=capData[PREV_CAP][def.label][i],cap=capData[CURRENT_CAP][def.label][i];
    const a=g180[def.label]+baseStatDefault(def.label,180,s),b=gMix[def.label]+baseStatDefault(def.label,CURRENT_CAP,s);
    const baseAcc=baseSpellAccuracyFor(s);
    const okNoteForValue=value=>def.label==='Power Pip %'&&value>=100?'100% reached':def.label==='Accuracy'&&value+baseAcc>=100?'100% accuracy':'';
    const putValue=(value)=>{
      const cell=tr.insertCell();
      const okNote=okNoteForValue(value);
      const main=document.createElement('span');main.className='value-main'+(okNote?' cap-ok':'');main.textContent=`${fmtNum(value)}${def.unit}`;cell.append(main);
      if(okNote)appendOkNote(cell,okNote);
    };
    putValue(a);
    putValue(b);
    const changeCell=tr.insertCell();
    const change=document.createElement('span');const delta=b-a;
    change.className='diff '+(delta>0?'pos':delta<0?'neg':'zero');change.textContent=`${delta>0?'+':''}${fmtNum(delta)}${def.unit}`;changeCell.append(change);
    const capCell=tr.insertCell();
    const capMain=document.createElement('span');capMain.className='value-main';capMain.textContent=`${fmtNum(cap)}${def.unit}`;capCell.append(capMain);
    const capSub=document.createElement('span');capSub.className='range';capSub.textContent=`${PREV_CAP} cap ${fmtNum(c0)}${def.unit}`;capCell.append(capSub);
    const extra=extraNeeded(def,i,g180,gMix);
    const need=tr.insertCell();cellNeedOnly(need,extra,def.unit);
    need.title=`${CURRENT_CAP} cap ${fmtNum(cap)}${def.unit} vs ${PREV_CAP} cap ${fmtNum(c0)}${def.unit}; total ${fmtNum(b)}${def.unit} vs ${fmtNum(a)}${def.unit}`;
  }
}
function renderFullCaps(){
  const s=schools[school];
  setSchoolLabel(document.getElementById('capsTitle'),s.name,`${s.name} - stat caps`);
  const table=document.getElementById('fullCapTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat',`Cap ${PREV_CAP} → ${CURRENT_CAP}`,'180','190','Sakura 190','Hanami 190'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if(i>=4)th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  const i=schools.indexOf(s);
  const picks0=Array(slots.length).fill(0),picks1=Array(slots.length).fill(1),picks2=Array(slots.length).fill(2),picks3=Array(slots.length).fill(3);
  const g0=capGearTotals(s,picks0),g1=capGearTotals(s,picks1),gs=capGearTotals(s,picks2),gh=capGearTotals(s,picks3);
  const addPipsCell=(tr,g)=>{
    const td=tr.insertCell();
    const main=document.createElement('span');main.className='value-main';main.textContent=`${g.Pips} / ${g.Power}`;td.append(main);
    const status=document.createElement('span');status.className='diff zero';status.textContent='0 / 0';td.append(status);
  };
  for(const def of capDefs){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';setStatLabel(th,def.label);tr.append(th);
    if(def.special==='pips'){
      tr.insertCell().textContent='+1 / +1';
      [g0,g1,gs,gh].forEach(g=>addPipsCell(tr,g));
      continue;
    }
    const c0=capData[PREV_CAP][def.label][i],c1=capData[CURRENT_CAP][def.label][i];
    tr.insertCell().textContent=`${fmtNum(c0)}${def.unit} → ${fmtNum(c1)}${def.unit}`;
    [g0,g1,gs,gh].forEach((g,gi)=>{
      const base=baseStatDefault(def.label,gi===0?180:190,s);
      const total=g[def.label]+base;
      const total180=g0[def.label]+baseStatDefault(def.label,180,s);
      const extra=extraNeeded(def,i,g0,g);
      const okNote=def.label==='Power Pip %'&&total>=100?'100% reached':def.label==='Accuracy'&&total+baseSpellAccuracyFor(s)>=100?'100% accuracy':'';
      const td=setNeedCell(tr,total,extra,def.unit,`${CURRENT_CAP} cap ${fmtNum(c1)}${def.unit} vs ${PREV_CAP} cap ${fmtNum(c0)}${def.unit}; total ${fmtNum(total)}${def.unit} vs ${PREV_CAP} total ${fmtNum(total180)}${def.unit}`,okNote);
      if(gi===2||gi===3)td.className='group-start';
    });
  }
}
function pickLabel(pick){
  const alt=altPickByIndex[pick];
  if(alt)return alt.label;
  return allSetLabels[pick]||allSetLabels[0];
}
function pickItemName(s,pi,pick,piece){
  const alt=altGearItem(s.name,piece,pick);
  if(alt)return alt.name;
  if(pick===2)return ((sakuraGear[s.name]||[])[pi]||{}).name||`Sakura ${piece}`;
  if(pick===3)return ((hanamiGear[s.name]||[])[pi]||{}).name||`Hanami ${piece}`;
  if(pick===4)return ((ghastlyGear[s.name]||[])[pi]||{}).name||`Ghastly ${piece}`;
  if(pick===1)return `${s.new} ${piece}`;
  return `${s.old} ${piece}`;
}
function jewelSlotsFor(result){
  const rows=[];
  let damageLeft=result.jewel.damage;
  slots.forEach((piece,pi)=>{
    const shapes=setSocketLayouts[result.picks[pi]][piece]||[];
    const circles=shapes.filter(shape=>shape==='Circle').length;
    if(!circles)return;
    const damage=Math.min(circles,damageLeft);
    damageLeft-=damage;
    rows.push({piece,circles,damage,pierce:circles-damage});
  });
  return rows;
}
function jewelSlotText(row,jewelDamage){
  if(!row)return 'no circle sockets';
  const parts=[];
  if(row.damage)parts.push(`${row.damage}x ${jewelDamage}% damage`);
  if(row.pierce)parts.push(`${row.pierce}x ${PIERCE_JEWEL}% pierce`);
  return `${row.circles} circle${row.circles===1?'':'s'}: ${parts.join(' + ')}`;
}
function petCompareText(pet){
  if(pet.label==='No pet'||pet.label==='No pet talents')return pet.label;
  const stats=[`+${fmtNum(pet.damage)}% damage`,`+${fmtNum(pet.pierce)}% pierce`];
  if(pet.resist)stats.push(`+${fmtNum(pet.resist)}% resist`);
  return `${pet.label} (${stats.join(', ')})`;
}
function capCompareResultText(total,cap){
  if(total>cap)return `${fmtNum(total)}% (cap hit, +${fmtNum(total-cap)}%)`;
  if(total===cap)return `${fmtNum(total)}% (cap hit)`;
  return `${fmtNum(total)}% (${fmtNum(cap-total)}% short)`;
}
function renderCapCompare(s,result,autoResult,hasLocks){
  const card=document.getElementById('capPlanCompare');
  const toggle=document.getElementById('toggleGearCompare');
  if(toggle){
    toggle.hidden=!hasLocks;
    toggle.setAttribute('aria-pressed',gearCompareOpen?'true':'false');
  }
  if(!card)return;
  card.hidden=!(hasLocks&&gearCompareOpen);
  if(card.hidden)return;
  const summary=document.getElementById('capPlanCompareSummary');
  const list=document.getElementById('capPlanCompareList');
  if(!summary||!list)return;
  summary.replaceChildren();
  list.replaceChildren();
  const makeRow=(label,value)=>
    {const item=document.createElement('div');item.className='gear-plan-row';const name=document.createElement('span');setIconLabel(name,label,labelEmojiInfo(label));const val=document.createElement('span');val.textContent=value;item.append(name,val);return item;};
  const diffValue=(autoText,pinnedText)=>{
    const val=document.createElement('span');
    const autoSpan=document.createElement('span');autoSpan.className='gear-plan-sockets';autoSpan.textContent=`Auto: ${autoText}`;
    const arrow=document.createElement('span');arrow.className='gear-compare-arrow';arrow.textContent=' -> ';
    const pinSpan=document.createElement('span');pinSpan.className='gear-plan-value';pinSpan.textContent=`Pinned: ${pinnedText}`;
    val.append(autoSpan,arrow,pinSpan);
    return val;
  };
  const changeRow=(label,autoText,pinnedText)=>{
    const item=document.createElement('div');item.className='gear-plan-row';
    const name=document.createElement('span');setIconLabel(name,label,labelEmojiInfo(label));
    item.append(name,diffValue(autoText,pinnedText));
    return item;
  };
  for(const [key,label] of [['Damage','Damage'],['Pierce','Pierce']]){
    const item=document.createElement('div');item.className='gear-plan-row';
    const name=document.createElement('span');setStatLabel(name,label);
    const autoText=capCompareResultText(autoResult.totals[key],autoResult.caps[key]);
    const pinnedText=capCompareResultText(result.totals[key],result.caps[key]);
    item.append(name,diffValue(autoText,pinnedText));
    summary.append(item);
  }
  let changed=0;
  let gearChanged=false;
  slots.forEach((piece,pi)=>{
    const autoPick=autoResult.picks[pi];
    const pinnedPick=result.picks[pi];
    if(autoPick===pinnedPick)return;
    gearChanged=true;changed++;
    const locked=hasLocks&&(gearLocksBySchool[s.name]||[])[pi]>=0;
    const label=locked?`${piece} (your pin)`:`${piece} (compensated)`;
    list.append(changeRow(label,`${pickLabel(autoPick)} ${pickItemName(s,pi,autoPick,piece)}`,`${pickLabel(pinnedPick)} ${pickItemName(s,pi,pinnedPick,piece)}`));
  });
  if(!gearChanged)list.append(makeRow('Gear','Unchanged'));
  const jewelDamage=jewelDamageFor(s);
  const autoJewelMap=new Map(jewelSlotsFor(autoResult).map(item=>[item.piece,item]));
  const pinJewelMap=new Map(jewelSlotsFor(result).map(item=>[item.piece,item]));
  const jewelSig=item=>item?`${item.circles}|${item.damage}|${item.pierce}`:'none';
  const autoJewelTotal=`+${autoResult.jewelTotals.Damage}% damage / +${autoResult.jewelTotals.Pierce}% pierce`;
  const pinJewelTotal=`+${result.jewelTotals.Damage}% damage / +${result.jewelTotals.Pierce}% pierce`;
  let jewelTotalChanged=false;
  if(autoJewelTotal!==pinJewelTotal){
    list.append(changeRow('Jewels',autoJewelTotal,pinJewelTotal));
    jewelTotalChanged=true;changed++;
  }
  let jewelSlotChanged=false;
  slots.forEach(piece=>{
    const a=autoJewelMap.get(piece),b=pinJewelMap.get(piece);
    if(!a&&!b)return;
    if(jewelSig(a)===jewelSig(b))return;
    jewelSlotChanged=true;changed++;
    list.append(changeRow(`${piece} jewels`,jewelSlotText(a,jewelDamage),jewelSlotText(b,jewelDamage)));
  });
  if(!jewelTotalChanged&&!jewelSlotChanged)list.append(makeRow('Jewels',`Unchanged (${pinJewelTotal})`));
  const autoPetText=petCompareText(autoResult.pet);
  const pinPetText=petCompareText(result.pet);
  if(autoPetText!==pinPetText){
    list.append(changeRow('Pet talents',autoPetText,pinPetText));
    changed++;
  }else{
    list.append(makeRow('Pet talents',`Unchanged (${pinPetText})`));
  }
  const autoMount=autoResult.mount,pinMount=result.mount;
  const mountChanged=autoMount.key!==pinMount.key||autoMount.damage!==pinMount.damage||autoMount.pierce!==pinMount.pierce;
  if(mountChanged){
    list.append(changeRow('Mount',autoMount.label,pinMount.label));
    changed++;
  }else{
    list.append(makeRow('Mount',`Unchanged (${pinMount.label})`));
  }
  if(!changed){
    const note=document.createElement('p');note.className='gear-plan-sub gear-compare-none';
    note.textContent='Your pinned pieces already match the auto build, so no compensation was needed.';
    list.append(note);
  }
}
function renderCapPlan(){
  const s=schools[school];
  const select=document.getElementById('petPreset');
  const presetKey=select&&select.value?select.value:'auto';
  const mountSelect=document.getElementById('mountPreset');
  const mountKey=mountSelect&&mountSelect.value?mountSelect.value:'auto';
  const capModeSelect=document.getElementById('capMode');
  const capMode=capModeSelect&&capModeSelect.value?capModeSelect.value:'total';
  if(presetKey==='custom'&&!customPetKeysBySchool[s.name])customPetKeysBySchool[s.name]=padPetKeys(lastCustomPetKeys||lastRenderedPetKeys[s.name]||[]);
  if(presetKey==='custom')lastCustomPetKeys=customPetKeysBySchool[s.name].slice();
  const customKeys=presetKey==='custom'?padPetKeys(customPetKeysBySchool[s.name]):null;
  const locks=gearLocksBySchool[s.name]||null;
  const hasLocks=!!(locks&&locks.some(value=>value>=0));
  const activeLocks=hasLocks?locks:null;
  const result=bestCapBuild(s,presetKey,mountKey,customKeys,activeLocks,capMode);
  const autoResult=hasLocks?bestCapBuild(s,presetKey,mountKey,customKeys,null,capMode):result;
  const displayedPetKeys=padPetKeys(presetKey==='custom'?customPetKeysBySchool[s.name]:result.pet.keys);
  lastRenderedPetKeys[s.name]=displayedPetKeys.slice();
  const summary=document.getElementById('capPlanSummary');summary.replaceChildren();
  const prevTotals=kpiSnapshot&&kpiSnapshot.school===s.name?kpiSnapshot.totals:null;
  const nextTotals={};
  [['Damage','Damage','%'],['Pierce','Pierce','%'],['Resist','Resist','%'],['Health','Health','']].forEach(([label,key,unit])=>{
    const total=result.totals[key],cap=result.caps[key],need=result.need[key];
    nextTotals[key]=total;
    const card=document.createElement('div');card.className='gear-kpi';
    const caption=document.createElement('span');caption.className='gear-kpi-label';setStatLabel(caption,label);
    const value=document.createElement('strong');value.className='gear-kpi-value';value.textContent=`${fmtNum(total)}${unit}`;
    const delta=document.createElement('span');
    delta.className='gear-kpi-delta diff '+(need>0?'need':need<0?'surplus':'zero');
    delta.textContent=need>0?`${fmtNum(need)}${unit} short of ${fmtNum(cap)}${unit}`:`Cap hit${total>cap?` (+${fmtNum(total-cap)}${unit})`:''}`;
    card.append(caption,value,delta);
    if(prevTotals&&prevTotals[key]!==total){
      const change=total-prevTotals[key];
      const changeBadge=document.createElement('span');
      changeBadge.className='gear-kpi-change '+(change>0?'pos':'neg');
      changeBadge.textContent=`${change>0?'▲':'▼'} ${change>0?'+':''}${fmtNum(change)}${unit}`;
      changeBadge.title='Change from previous selection';
      card.classList.add('gear-kpi-changed');
      card.append(changeBadge);
    }
    summary.append(card);
  });
  kpiSnapshot={school:s.name,totals:nextTotals};
  const clearLocksButton=document.getElementById('clearGearLocks');
  if(clearLocksButton)clearLocksButton.hidden=!hasLocks;
  const gearHost=document.getElementById('capPlanGear');gearHost.replaceChildren();
  const pinnedNames=[];
  const autoPickFor=pi=>{
    if(!hasLocks||locks[pi]<0)return result.picks[pi];
    const without=locks.slice();
    without[pi]=-1;
    if(!without.some(value=>value>=0))return autoResult.picks[pi];
    return bestCapBuild(s,presetKey,mountKey,customKeys,without,capMode).picks[pi];
  };
  slots.forEach((piece,pi)=>{
    const pick=result.picks[pi];
    const autoPick=autoPickFor(pi);
    const locked=hasLocks&&locks[pi]>=0?locks[pi]:-1;
    if(locked>=0)pinnedNames.push(`${piece} ${pickLabel(locked)}`);
    const row=document.createElement('div');row.className='gear-plan-row gear-plan-lock-row';
    const slot=document.createElement('span');setSlotLabel(slot,piece);
    const lockSelect=document.createElement('select');
    lockSelect.className='gear-lock-select'+(locked>=0?' is-locked':'');
    lockSelect.setAttribute('aria-label',`${s.name} ${piece} gear lock`);
    const autoOption=document.createElement('option');
    autoOption.value='-1';
    autoOption.textContent=`Auto - ${pickLabel(autoPick)} ${pickItemName(s,pi,autoPick,piece)}`;
    lockSelect.append(autoOption);
    allSetLabels.forEach((label,li)=>{
      const option=document.createElement('option');
      option.value=String(li);
      option.textContent=`${label} - ${pickItemName(s,pi,li,piece)}`;
      lockSelect.append(option);
    });
    altPickDefs.filter(def=>def.slots.includes(piece)&&altGearItem(s.name,piece,def.pick)).forEach(def=>{
      const option=document.createElement('option');
      option.value=String(def.pick);
      option.textContent=`${def.pinLabel} - ${pickItemName(s,pi,def.pick,piece)}`;
      lockSelect.append(option);
    });
    lockSelect.value=locked>=0?String(locked):'-1';
    lockSelect.title=lockSelect.options[lockSelect.selectedIndex].textContent;
    lockSelect.addEventListener('change',()=>{
      const state=gearLocksFor(s);
      state[pi]=Number(lockSelect.value);
      if(view===5)renderCapPlan();
    });
    row.append(slot,lockSelect);gearHost.append(row);
  });
  const lockNote=document.getElementById('capPlanLockNote');
  if(lockNote){
    if(hasLocks){
      const remaining=slots.length-pinnedNames.length;
      const freedom=[];
      if(remaining)freedom.push(`${remaining} unpinned gear slot${remaining===1?'':'s'}`);
      freedom.push('circle jewels');
      if(presetKey==='auto')freedom.push('pet talents');
      if(mountKey==='auto')freedom.push('mount');
      lockNote.hidden=false;
      lockNote.textContent=`Pinned ${pinnedNames.length} piece${pinnedNames.length===1?'':'s'} (${pinnedNames.join(', ')}). Re-picked for compensation: ${freedom.join(', ')}.`;
    }else{
      lockNote.hidden=true;
      lockNote.textContent='';
    }
  }
  renderCapCompare(s,result,autoResult,hasLocks);
  const jewelHost=document.getElementById('capPlanJewels');jewelHost.replaceChildren();
  const circleRows=[];
  slots.forEach((piece,pi)=>{
    const pick=result.picks[pi];
    const shapes=setSocketLayouts[pick][piece]||[];
    const circles=shapes.filter(shape=>shape==='Circle').length;
    if(circles)circleRows.push({piece,shapes,circles});
  });
  const totalCircles=circleRows.reduce((total,row)=>total+row.circles,0);
  if(!totalCircles){
    const empty=document.createElement('p');empty.className='gear-plan-sub';empty.textContent='No circle sockets in this build.';jewelHost.append(empty);
  }else{
    const summary=document.createElement('div');summary.className='gear-jewel-summary';
    const count=document.createElement('span');count.className='gear-jewel-count';
    count.textContent=`${totalCircles} circle socket${totalCircles===1?'':'s'}`;
    const dmgStat=document.createElement('span');dmgStat.className='gear-jewel-stat gear-jewel-val--damage';
    dmgStat.textContent=`+${result.jewelTotals.Damage}% damage`;
    const pierceStat=document.createElement('span');pierceStat.className='gear-jewel-stat gear-jewel-val--pierce';
    pierceStat.textContent=`+${result.jewelTotals.Pierce}% pierce`;
    summary.append(count,dmgStat,pierceStat);
    const chips=document.createElement('div');chips.className='gear-jewel-chips';
    let damageLeft=result.jewel.damage;
    circleRows.forEach(row=>{
      const damage=Math.min(row.circles,damageLeft);damageLeft-=damage;
      const pierce=row.circles-damage;
      const chip=document.createElement('span');chip.className='gear-jewel-chip';
      chip.title=`Item sockets: ${row.shapes.join(', ')}`;
      const slot=document.createElement('span');slot.className='gear-jewel-slot';setSlotLabel(slot,row.piece);
      chip.append(slot);
      const parts=[];
      if(damage)parts.push([`${damage}× ${result.jewel.jewelDamage}% dmg`,'damage']);
      if(pierce)parts.push([`${pierce}× ${PIERCE_JEWEL}% pierce`,'pierce']);
      parts.forEach(([text,kind],idx)=>{
        if(idx)chip.append(document.createTextNode(' + '));
        const value=document.createElement('span');value.className=`gear-jewel-val gear-jewel-val--${kind}`;value.textContent=text;chip.append(value);
      });
      chips.append(chip);
    });
    jewelHost.append(summary,chips);
  }
  const talentHost=document.getElementById('petTalentGrid');
  if(talentHost){
    talentHost.replaceChildren();
    displayedPetKeys.forEach((selectedKey,idx)=>{
      const wrap=document.createElement('div');wrap.className='gear-pet-talent';
      const label=document.createElement('label');label.htmlFor=`petTalent${idx}`;label.textContent=petSlotLabels[idx];
      const talentSelect=document.createElement('select');talentSelect.id=`petTalent${idx}`;
      talentSelect.setAttribute('aria-label',`${s.name} pet ${petSlotLabels[idx].toLowerCase()}`);
      const empty=document.createElement('option');empty.value='';empty.textContent=idx===5?'None':'Empty';talentSelect.append(empty);
      petTalentGroups.forEach(group=>{
        const optgroup=document.createElement('optgroup');optgroup.label=group.label;
        group.keys.forEach(key=>{
          const option=document.createElement('option');option.value=key;option.textContent=petNameFor(s,key);optgroup.append(option);
        });
        talentSelect.append(optgroup);
      });
      talentSelect.value=selectedKey||'';
      talentSelect.addEventListener('change',()=>{
        const activeSelect=document.getElementById('petPreset');
        const wasCustom=activeSelect&&activeSelect.value==='custom';
        const next=padPetKeys(wasCustom?(customPetKeysBySchool[s.name]||displayedPetKeys):displayedPetKeys);
        const old=next[idx],picked=talentSelect.value;
        next[idx]=picked;
        if(picked){
          const dup=next.findIndex((key,di)=>di!==idx&&key===picked);
          if(dup>=0)next[dup]=old;
        }
        customPetKeysBySchool[s.name]=next;
        lastCustomPetKeys=next.slice();
        if(activeSelect)activeSelect.value='custom';
        if(view===5)renderCapPlan();
      });
      wrap.append(label,talentSelect);talentHost.append(wrap);
    });
  }
  const petSummaryHost=document.getElementById('capPlanPetSummary');
  if(petSummaryHost){
    petSummaryHost.replaceChildren();
    const summaryLabel=document.createElement('span');summaryLabel.className='gear-pet-summary-label';setIconLabel(summaryLabel,'Pet',labelEmojiInfo('Pet'));
    const chips=document.createElement('div');chips.className='gear-pet-chips';
    const names=result.pet.talents&&result.pet.talents.length?result.pet.talents:[result.pet.label];
    names.forEach(name=>{
      const chip=document.createElement('span');chip.className='gear-pet-chip';chip.textContent=name;chips.append(chip);
    });
    petSummaryHost.append(summaryLabel,chips);
  }
  const petHost=document.getElementById('capPlanPet');petHost.replaceChildren();
  const petRow=(label,value)=>{
    const row=document.createElement('div');row.className='gear-plan-row';
    const name=document.createElement('span');setIconLabel(name,label,labelEmojiInfo(label));
    const val=document.createElement('span');val.textContent=value;row.append(name,val);return row;
  };
  petHost.append(
    petRow('Pet damage',`+${fmtNum(result.pet.damage)}%`),
    petRow('Pet pierce',`+${fmtNum(result.pet.pierce)}%`),
    petRow('Pet resist',`+${fmtNum(result.pet.resist)}%`),
    petRow('Mount',result.mount.label)
  );
  const petNote=document.createElement('p');petNote.className='gear-plan-sub';
  petNote.textContent='Pet values use 2.0 (255/250/260/260/250) incl. selfish talents.';
  petHost.append(petNote);
  const baseRefHost=document.getElementById('capPlanBaseRef');
  if(baseRefHost){
    baseRefHost.replaceChildren();
    baseRefHost.setAttribute('aria-label',`Level ${CURRENT_CAP} base stats without gear`);
    const head=document.createElement('div');head.className='gear-base-ref-head';
    const title=document.createElement('span');title.className='gear-base-ref-title';title.textContent=`Level ${CURRENT_CAP} base stats`;
    const note=document.createElement('span');note.className='gear-base-ref-note';note.textContent='without gear';
    head.append(title,note);
    const hpRow=document.createElement('div');hpRow.className='gear-base-ref-row';
    const hpLabel=document.createElement('span');hpLabel.className='gear-base-ref-label';setStatLabel(hpLabel,'HP');hpRow.append(hpLabel);
    for(const sc of schools){
      const chip=document.createElement('span');chip.className='gear-base-ref-chip';
      const school=document.createElement('span');school.className='gear-base-ref-name';setSchoolLabel(school,sc.name);
      const value=document.createElement('strong');value.textContent=fmtNum(baseHealthFor(sc,CURRENT_CAP));
      chip.append(school,value);hpRow.append(chip);
    }
    const commonRow=document.createElement('div');commonRow.className='gear-base-ref-row';
    [
      ['Mana',baseManaFor(CURRENT_CAP),''],
      ['Power pip',baseStatDefault('Power Pip %',CURRENT_CAP,s),'%'],
      ['Shadow',baseStatDefault('Shadow',CURRENT_CAP,s),''],
      ['Archmastery',baseStatDefault('Archmastery',CURRENT_CAP,s),'']
    ].forEach(([label,value,unit])=>{
      const chip=document.createElement('span');chip.className='gear-base-ref-chip';
      const name=document.createElement('span');name.className='gear-base-ref-name';setStatLabel(name,label);
      const val=document.createElement('strong');val.textContent=`${fmtNum(value)}${unit}`;
      chip.append(name,val);commonRow.append(chip);
    });
    baseRefHost.append(head,hpRow,commonRow);
  }
  const allTable=document.getElementById('capPlanAllTable');
  if(allTable){
    const allRows=capPlanAllResults(capMode);
    allTable.replaceChildren();
    const allHead=allTable.createTHead().insertRow();
    ['School','Damage','Pierce','Missing','Best pet (damage / pierce)','Mount'].forEach(label=>{
      const th=document.createElement('th');th.scope='col';setIconLabel(th,label,labelEmojiInfo(label));allHead.append(th);
    });
    const allBody=allTable.createTBody();
    for(const {school:sc,result:r} of allRows){
      const gi=schools.indexOf(sc);
      const tr=allBody.insertRow();
      const name=document.createElement('th');name.scope='row';setSchoolLabel(name,sc.name);tr.append(name);
      const damageCell=tr.insertCell();
      const damageMain=document.createElement('span');damageMain.className='value-main';damageMain.textContent=`${fmtNum(r.totals.Damage)}% / ${fmtNum(capData[CURRENT_CAP].Damage[gi])}%`;damageCell.append(damageMain);
      const pierceCell=tr.insertCell();
      const pierceMain=document.createElement('span');pierceMain.className='value-main';pierceMain.textContent=`${fmtNum(r.totals.Pierce)}% / ${fmtNum(capData[CURRENT_CAP].Pierce[gi])}%`;pierceCell.append(pierceMain);
      const gapCell=tr.insertCell();
      gapCell.className='diff '+((r.need.Damage||r.need.Pierce)?'need':'zero');
      setGapLabel(gapCell,r);
      const petCell=tr.insertCell();
      petCell.textContent=`${r.pet.damage} / ${r.pet.pierce}`;
      petCell.title=r.pet.label;
      const mountCell=tr.insertCell();
      mountCell.textContent=r.mount.key==='none'?'None':r.mount.damage?`+${r.mount.damage}% dmg`:`+${r.mount.pierce}% pierce`;
      mountCell.title=r.mount.label;
      if(!r.need.Damage&&!r.need.Pierce)tr.className='gear-cap-hit';
    }
  }
  const table=document.getElementById('capPlanTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','Gear','Jewels','Pet','Mount','Total',`${CURRENT_CAP} cap`,'Missing / Surplus'].forEach((label,idx)=>{
    const th=document.createElement('th');th.scope='col';setIconLabel(th,label,labelEmojiInfo(label));if(idx===2||idx===5)th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  const ordered=[...capPlanPrimary,...capKeys.filter(key=>!capPlanPrimary.includes(key))];
  const i=schools.indexOf(s);
  ordered.forEach(key=>{
    const def=capDefs.find(item=>item.label===key);
    const unit=def?def.unit:'';
    const primary=capPlanPrimary.includes(key);
    const gear=result.gearTotals[key]||0;
    const base=baseStatDefault(key,CURRENT_CAP,s);
    const jewel=primary?(result.jewelTotals[key]||0):0;
    const pet=primary?(result.petTotals[key]||0):0;
    const mount=primary?(result.mountTotals[key]||0):0;
    const total=primary?result.totals[key]:gear+base;
    const cap=capData[CURRENT_CAP][key][i];
    const need=cap-total;
    const tr=tbody.insertRow();
    if(key===ordered[capPlanPrimary.length])tr.className='gear-bonus-start';
    const th=document.createElement('th');th.scope='row';setStatLabel(th,def?def.label:key);tr.append(th);
    const gearTd=tr.insertCell();const gearMain=document.createElement('span');gearMain.className='value-main';gearMain.textContent=`${fmtNum(gear)}${unit}`;gearTd.append(gearMain);
    if(base){const baseSub=document.createElement('span');baseSub.className='range base-note';baseSub.textContent=`+${fmtNum(base)}${unit} base`;wrapValueNote(gearMain,baseSub);}
    tr.insertCell().textContent=jewel?`+${fmtNum(jewel)}${unit}`:'-';
    tr.insertCell().textContent=pet?`+${fmtNum(pet)}${unit}`:'-';
    tr.insertCell().textContent=mount?`+${fmtNum(mount)}${unit}`:'-';
    const okNote=key==='Power Pip %'&&total>=100?'100% reached':key==='Accuracy'&&total+baseSpellAccuracyFor(s)>=100?'100% accuracy':'';
    const totalTd=tr.insertCell();const totalMain=document.createElement('span');totalMain.className='value-main'+(okNote?' cap-ok':'');totalMain.textContent=`${fmtNum(total)}${unit}`;totalTd.append(totalMain);
    if(okNote)appendOkNote(totalTd,okNote);
    if(key==='Accuracy')totalTd.title=`${s.name} base spell accuracy ${fmtNum(baseSpellAccuracyFor(s))}% + ${fmtNum(total)}${unit} = ${fmtNum(total+baseSpellAccuracyFor(s))}%`;
    tr.insertCell().textContent=`${fmtNum(cap)}${unit}`;
    const needTd=tr.insertCell();cellNeedOnly(needTd,need,unit);
  });
  syncUrl();
}
function renderPiece(){
  const s=schools[school],piece=slots[slot];
  document.getElementById('name').textContent=`${s.old} ${piece}  ->  ${s.new} ${piece}`;
  draw(document.getElementById('old'),images[0],s,180);
  draw(document.getElementById('new'),images[1],s,190);
  const box=document.getElementById('stats');box.replaceChildren();
  const title=document.createElement('h2');setSchoolLabel(title,s.name,`${s.name} - ${piece}`);box.append(title);
  const table=document.createElement('table');
  table.innerHTML='<thead><tr><th>Stat</th><th>180</th><th>190</th><th>Diff</th></tr></thead><tbody></tbody>';
  for(const [label,a,b] of rowsFor(s,piece)){
    if((a||0)===0&&(b||0)===0)continue;
    const row=table.tBodies[0].insertRow();
    const unit=unitFor(label);
    const values=[a===null?'-':`${a}${unit}`,b===null?'-':`${b}${unit}`,a===null||b===null?'-':`${b-a>=0?'+':''}${b-a}${unit}`];
    const labelCell=row.insertCell();setStatLabel(labelCell,label.replace(/ %$/,''));
    values.forEach(v=>row.insertCell().textContent=v);
  }
  box.append(table);
  if(piece==='Wand'){
    const note=document.createElement('p');note.textContent='School and universal damage/critical are combined.';box.append(note);
  }
}
function render(){
  if(gearBuilderOnly){
    document.getElementById('capPlan').hidden=false;
    tabs('schools',schools.map(x=>x.name),i=>{school=i;render();},school);
    renderCapPlan();
    return;
  }
  const viewNames=['Piece comparison','190 Sets','Full set overview','Build a set','Stat caps'];
  if(view<0||view>=viewNames.length)view=0;
  tabs('views',viewNames,i=>{view=i;render();},view);
  const pieceView=view===0,setsView=view===1,overview=view===2,builder=view===3,caps=view===4;
  document.getElementById('slots').hidden=!(pieceView||setsView);
  document.getElementById('name').hidden=overview||builder||caps;
  document.getElementById('pieceDesc').hidden=!pieceView;
  document.querySelector('.gear-workspace').hidden=!pieceView;
  document.getElementById('sets190').hidden=!setsView;
  document.getElementById('overview').hidden=!overview;
  document.getElementById('builder').hidden=!builder;
  document.getElementById('caps').hidden=!caps;
  tabs('schools',schools.map(x=>x.name),i=>{school=i;render();},school);
  if(pieceView||setsView)tabs('slots',slots,i=>{slot=i;render();},slot);
  if(setsView){renderSets190();syncUrl();return;}
  if(overview){renderOverview();syncUrl();return;}
  if(builder){renderBuilder();syncUrl();return;}
  if(caps){renderFullCaps();syncUrl();return;}
  renderPiece();syncUrl();
}
function setAll(pick){const name=schools[school].name;mix[name].fill(pick);autoPicked[name]=true;renderBuilder();}
const autoBestButton=document.getElementById('autoBest');
if(autoBestButton)autoBestButton.onclick=()=>{const name=schools[school].name;mix[name]=bestAutoPicks(schools[school]).picks.slice();autoPicked[name]=true;renderBuilder();};
[['all180',0],['all190',1],['allSakura',2],['allHanami',3],['allGhastly',4]].forEach(([id,pick])=>{
  const button=document.getElementById(id);if(button)button.onclick=()=>setAll(pick);
});
const petPresetSelect=document.getElementById('petPreset');
if(petPresetSelect){
  petPresetDefs.forEach(def=>{
    const option=document.createElement('option');option.value=def.key;option.textContent=def.label;petPresetSelect.append(option);
  });
  petPresetSelect.value='auto';
  petPresetSelect.addEventListener('change',()=>{
    const s=schools[school];
    if(petPresetSelect.value==='custom'&&!customPetKeysBySchool[s.name]){
      customPetKeysBySchool[s.name]=padPetKeys(lastRenderedPetKeys[s.name]||[]);
      lastCustomPetKeys=customPetKeysBySchool[s.name].slice();
    }
    if(gearBuilderOnly||view===5)renderCapPlan();
  });
}
const mountPresetSelect=document.getElementById('mountPreset');
if(mountPresetSelect){
  mountPresetDefs.forEach(def=>{
    const option=document.createElement('option');option.value=def.key;option.textContent=def.label;mountPresetSelect.append(option);
  });
  mountPresetSelect.value='auto';
  mountPresetSelect.addEventListener('change',()=>{if(gearBuilderOnly||view===5)renderCapPlan();});
}
const capModeSelect=document.getElementById('capMode');  if(capModeSelect){
  capModeDefs.forEach(def=>{
    const option=document.createElement('option');option.value=def.key;option.textContent=def.label;capModeSelect.append(option);
  });
  capModeSelect.value='total';
  capModeSelect.addEventListener('change',()=>{if(gearBuilderOnly||view===5)renderCapPlan();});
}
const clearGearLocksButton=document.getElementById('clearGearLocks');
if(clearGearLocksButton)clearGearLocksButton.addEventListener('click',()=>{
  delete gearLocksBySchool[schools[school].name];
  if(gearBuilderOnly||view===5)renderCapPlan();
});
const toggleGearCompareButton=document.getElementById('toggleGearCompare');
if(toggleGearCompareButton)toggleGearCompareButton.addEventListener('click',()=>{
  gearCompareOpen=!gearCompareOpen;
  if(gearBuilderOnly||view===5)renderCapPlan();
});
function parsePetTalentsParam(value){
  const parts=String(value||'').split(',').slice(0,petSlotLabels.length);
  const seen=new Set();
  const keys=parts.map(key=>{
    const clean=key==='-'?'':key;
    if(!clean||seen.has(clean)||(!petSelfishDefs[clean]&&!petTalentByKey[clean]))return '';
    seen.add(clean);
    return clean;
  });
  return padPetKeys(keys);
}
function applyUrlState(){
  const params=new URLSearchParams(window.location.search);
  if(!params.toString())return;
  if(gearBuilderOnly||urlParamsIndicateBuilder(params))view=5;
  const schoolParam=params.get('school');
  if(schoolParam){
    const index=schools.findIndex(sc=>sc.name.toLowerCase()===schoolParam.toLowerCase());
    if(index>=0)school=index;
  }
  const schoolName=schools[school].name;
  const pinsParam=params.get('pins');
  if(pinsParam){
    const parsed=Array(slots.length).fill(-1);
    const parts=pinsParam.split(',');
    slots.forEach((piece,pi)=>{
      const raw=parts[pi];
      if(raw===undefined||raw==='')return;
      const pick=Number(raw);
      if(!Number.isInteger(pick)||pick<0)return;
      if(pick<allSetLabels.length){parsed[pi]=pick;return;}
      const def=altPickByIndex[pick];
      if(def&&def.slots.includes(piece)&&altGearItem(schoolName,piece,pick))parsed[pi]=pick;
    });
    gearLocksBySchool[schoolName]=parsed;
  }
  const petParam=params.get('pet');
  if(petParam&&petPresetDefs.some(def=>def.key===petParam)){
    petPresetSelect.value=petParam;
    if(petParam==='custom'){
      customPetKeysBySchool[schoolName]=parsePetTalentsParam(params.get('talents'));
      lastCustomPetKeys=customPetKeysBySchool[schoolName].slice();
    }
  }
  const mountParam=params.get('mount');
  if(mountParam&&mountPresetDefs.some(def=>def.key===mountParam))mountPresetSelect.value=mountParam;
  const capParam=params.get('capFocus');
  if(capParam&&capModeDefs.some(def=>def.key===capParam))capModeSelect.value=capParam;
}
function syncUrl(){
  if(!window.history||typeof window.history.replaceState!=='function')return;
  try{
    const url=new URL(window.location.href);
    ['view','school','pins','pet','talents','mount','capFocus'].forEach(key=>url.searchParams.delete(key));
    if(gearBuilderOnly||view===5){
      const s=schools[school];
      url.searchParams.set('view','gear-builder');
      url.searchParams.set('school',s.name);
      const petKey=petPresetSelect&&petPresetSelect.value?petPresetSelect.value:'auto';
      url.searchParams.set('pet',petKey);
      if(petKey==='custom'){
        const keys=padPetKeys(customPetKeysBySchool[s.name]||lastRenderedPetKeys[s.name]||[]);
        url.searchParams.set('talents',keys.map(key=>key||'-').join(','));
      }
      url.searchParams.set('mount',mountPresetSelect&&mountPresetSelect.value?mountPresetSelect.value:'auto');
      url.searchParams.set('capFocus',capModeSelect&&capModeSelect.value?capModeSelect.value:'total');
      const locks=gearLocksBySchool[s.name];
      if(locks&&locks.some(value=>value>=0))url.searchParams.set('pins',locks.join(','));
    }
    const next=url.pathname+url.search+url.hash;
    const current=window.location.pathname+window.location.search+window.location.hash;
    if(next!==current)window.history.replaceState(null,'',next);
  }catch(error){}
}
if(!redirectToGearBuilder){
  applyUrlState();
  images.forEach(img=>{img.onload=render;img.onerror=()=>{const stats=document.getElementById('stats');if(stats)stats.textContent='A source chart could not load.'};});
  render();
}
