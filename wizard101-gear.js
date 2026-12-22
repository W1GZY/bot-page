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
const images=[new Image(),new Image()];images[0].src='assets/wizard101/gear-180.jpg?v=06fd0684';images[1].src='assets/wizard101/gear-190.jpg?v=ffb98019';
let school=0,slot=0,view=0;
function tabs(id,items,onClick,selected){document.getElementById(id).replaceChildren(...items.map((name,i)=>{const button=document.createElement('button');button.textContent=name;button.type='button';button.setAttribute('aria-pressed',String(i===selected));button.onclick=()=>onClick(i);return button}))}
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
function rowsFor(s,piece){
  const slotIndex=slots.indexOf(piece);
  const [oldStats,newStats]=gear[s.name][slotIndex];
  const sk=(sakuraGear[s.name]||[])[slotIndex]||{};
  const sv=field=>sk[field]||0;
  const row=(label,a,b,c)=>[label,a,b,c];
  const pair=(label,i,field)=>row(label,oldStats[i],newStats[i],sv(field));
  if(piece==='Wand'){
    return [
      pair('Block rating',0,'block'),
      row(`${s.name} critical rating (combined)`,oldStats[1]+oldStats[7],newStats[1]+newStats[7],sv('crit')+sv('critU')),
      row(`${s.name} damage (combined)`,oldStats[2]+oldStats[4],newStats[2]+newStats[4],sv('damage')+sv('damageU')),
      pair('Starting power pips',3,'startingPower'),pair('Pierce',5,'pierce'),pair('Pip conversion rating',6,'schoolPip'),pair('Accuracy %',8,'accuracy'),
      row('Universal pip conversion',0,0,sv('univPip')),
      row('Shadow rating',0,0,sv('shadow'))
    ];
  }
  if(piece==='Athame'){
    return [pair('HP',0,'hp'),pair('Mana',1,'mana'),pair('Power pip chance %',2,'ppc'),pair('Block rating',3,'block'),
      row('Damage (combined)',oldStats[4]+oldStats[5],newStats[4]+newStats[5],sv('damage')+sv('damageU')),
      row('Outgoing healing %',0,0,sv('heal'))];
  }
  if(piece==='Ring'){
    return [pair('HP',0,'hp'),pair('Mana',1,'mana'),pair('Power pip chance %',2,'ppc'),
      row('Damage (combined)',oldStats[3]+oldStats[5],newStats[3]+newStats[5],sv('damage')+sv('damageU')),
      row(`${s.name} critical rating`,oldStats[4],newStats[4],sv('crit')+sv('critU')),
      row('Outgoing healing %',0,0,sv('heal'))];
  }
  if(piece==='Amulet'){
    return [pair('Block rating',0,'block'),pair('Resist',1,'resist'),pair(`${s.name} pip conversion`,2,'schoolPip'),pair('HP',3,'hp'),pair('Universal pip conversion',4,'univPip')];
  }
  if(piece==='Deck'){
    return [pair('Max spells',0,'maxSpells'),pair('Max copies',1,'maxCopies'),pair('School copies',2,'schoolCopies'),pair('Sideboard',3,'sideboard'),pair('HP',4,'hp'),
      pair('Block rating',5,'block'),pair(`${s.name} critical rating`,6,'crit'),pair('Starting pips',7,'startingPip'),pair('Archmastery rating',8,'arch'),
      row(`${s.name} pip conversion`,0,0,sv('schoolPip'))];
  }
  const fields={HP:'hp','Power pip chance %':'ppc','Block rating':'block',Resist:'resist','Accuracy %':'accuracy',Pierce:'pierce','Critical rating':'crit',Damage:'damage'};
  const friendly={Damage:`${s.name} damage`,Pierce:`${s.name} pierce`,'Critical rating':`${s.name} critical rating`,'Accuracy %':`${s.name} accuracy %`};
  const rows=statKeys[piece].map((label,i)=>row(friendly[label]||label,oldStats[i],newStats[i],sv(fields[label])));
  rows.push(row('Shadow rating',0,0,sv('shadow')));
  return rows;
}
const overviewStats=[
  ['HP',''],['Mana',''],
  ['Archmastery rating',''],['Shadow rating',''],['Block rating',''],['Resist','%'],
  ['Damage (school + universal)','%'],['Critical rating (school + universal)',''],
  ['School accuracy','%'],['School pierce','%'],
  ['School pip conversion',''],['Universal pip conversion',''],
  ['Power pip chance','%'],['Starting power pips',''],['Outgoing Heal','%'],
  ['Max spells',''],['Max copies',''],['School copies',''],['Sideboard','']
];
function canonicalStat(s,label){
  const name=s.name;
  if(label===`${name} damage (combined)`||label===`${name} damage`||label==='Damage (combined)')return 'Damage (school + universal)';
  if(label===`${name} critical rating (combined)`||label===`${name} critical rating`)return 'Critical rating (school + universal)';
  if(label===`${name} accuracy %`||label==='Accuracy %')return 'School accuracy';
  if(label===`${name} pierce`||label==='Pierce')return 'School pierce';
  if(label===`${name} pip conversion`||label==='Pip conversion rating')return 'School pip conversion';
  if(label==='Power pip chance %')return 'Power pip chance';
  if(label==='Starting pips')return 'Starting power pips';
  if(label==='Shadow rating')return 'Shadow rating';
  if(label==='Outgoing healing %')return 'Outgoing Heal';
  return label;
}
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
const capDefs=[
  ['Health',''],['Mana',''],['Damage','%'],['Pierce','%'],['Resist','%'],['Accuracy','%'],
  ['Critical',''],['Block',''],['Pip Conserve',''],['Power Pip %','%'],
  ['Shadow',''],['Outgoing Heal','%'],['Archmastery',''],['Pips / Power','']
].map(([label,unit])=>({label,unit,special:label==='Pips / Power'?'pips':''}));
const gearCapKey={
  'HP':'Health','Mana':'Mana','Damage (school + universal)':'Damage','School pierce':'Pierce',
  'Resist':'Resist','School accuracy':'Accuracy','Critical rating (school + universal)':'Critical',
  'Block rating':'Block','School pip conversion':'Pip Conserve','Universal pip conversion':'Pip Conserve',
  'Power pip chance':'Power Pip %','Archmastery rating':'Archmastery','Shadow rating':'Shadow','Outgoing Heal':'Outgoing Heal'
};
function capGearTotals(s,picks){
  const out=Object.fromEntries(capDefs.filter(d=>!d.special).map(d=>[d.label,0]));
  out.Pips=0;out.Power=0;
  for(let pi=0;pi<slots.length;pi++){
    const pick=picks[pi]||0;
    for(const [label,a,b,c] of rowsFor(s,slots[pi])){
      if(a===null||b===null)continue;
      const v=pick===2?c:pick===1?b:a;
      if(label==='Starting pips'){out.Pips+=v;continue;}
      if(label==='Starting power pips'){out.Power+=v;continue;}
      const capKey=gearCapKey[canonicalStat(s,label)];
      if(capKey)out[capKey]+=v;
    }
  }
  return out;
}
const fmtNum=v=>v.toLocaleString('en-US');
const signed=v=>`${v>0?'+':''}${fmtNum(v)}`;
function cellNeedOnly(td,need,unit){
  const span=document.createElement('span');
  if(need>0){span.className='diff need';span.textContent=`Need +${fmtNum(need)}${unit}`;}
  else if(need<0){span.className='diff surplus';span.textContent=`Surplus ${fmtNum(-need)}${unit}`;}
  else {span.className='diff zero';span.textContent='0 needed';}
  td.append(span);
}
function cellGap(td,gap,unit){
  const span=document.createElement('span');
  if(gap>0){span.className='diff need';span.textContent=`${fmtNum(gap)}${unit}`;}
  else if(gap<0){span.className='diff surplus';span.textContent=`Surplus ${fmtNum(-gap)}${unit}`;}
  else {span.className='diff zero';span.textContent='0';}
  td.append(span);
}
function fullSetTotals(s){
  const totals=new Map();
  for(const piece of slots){
    for(const [label,a,b,c] of rowsFor(s,piece)){
      if(a===null||b===null)continue;
      const key=canonicalStat(s,label);
      const cur=totals.get(key)||[0,0,0];
      cur[0]+=a;cur[1]+=b;cur[2]+=c;
      totals.set(key,cur);
    }
  }
  return totals;
}
const mix=Object.fromEntries(schools.map(s=>[s.name,Array(slots.length).fill(0)]));
function builderTotals(s){
  const old=new Map(),cur=new Map();
  slots.forEach((piece,pi)=>{
    const pick=mix[s.name][pi]||0;
    for(const [label,a,b,c] of rowsFor(s,piece)){
      if(a===null||b===null)continue;
      const key=canonicalStat(s,label);
      const add=(map,v)=>map.set(key,(map.get(key)||0)+v);
      add(old,a);add(cur,pick===2?c:pick===1?b:a);
    }
  });
  return {old,cur};
}
function renderBuilderCaps(s){
  const table=document.getElementById('builderCapTable');table.replaceChildren();
  const i=schools.indexOf(s);
  const g180=capGearTotals(s,Array(slots.length).fill(0));
  const gMix=capGearTotals(s,mix[s.name]);
  const hr=table.createTHead().insertRow();
  for(const label of ['Stat','Full 180','180 cap','Lacking','Your mix','190 cap','Lacking','Extra needed*']){
    const th=document.createElement('th');th.scope='col';th.textContent=label;hr.append(th);
  }
  const tbody=table.createTBody();
  for(const def of capDefs){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';th.textContent=def.label;tr.append(th);
    if(def.special==='pips'){
      tr.insertCell().textContent=`${g180.Pips} / ${g180.Power}`;
      tr.insertCell().textContent='+1 / +1';
      cellGap(tr.insertCell(),0,'');
      tr.insertCell().textContent=`${gMix.Pips} / ${gMix.Power}`;
      tr.insertCell().textContent='+1 / +1';
      cellGap(tr.insertCell(),0,'');
      cellNeedOnly(tr.insertCell(),0,'');
      continue;
    }
    const c0=capData[180][def.label][i],c1=capData[190][def.label][i];
    const a=g180[def.label],b=gMix[def.label];
    tr.insertCell().textContent=`${fmtNum(a)}${def.unit}`;
    tr.insertCell().textContent=`${fmtNum(c0)}${def.unit}`;
    cellGap(tr.insertCell(),Math.max(0,c0-a),def.unit);
    tr.insertCell().textContent=`${fmtNum(b)}${def.unit}`;
    tr.insertCell().textContent=`${fmtNum(c1)}${def.unit}`;
    cellGap(tr.insertCell(),Math.max(0,c1-b),def.unit);
    const td=tr.insertCell();
    cellNeedOnly(td,(c1-c0)-(b-a),def.unit);
    td.title=`cap ${fmtNum(c0)}${def.unit} to ${fmtNum(c1)}${def.unit}; gear ${fmtNum(a)}${def.unit} to ${fmtNum(b)}${def.unit}`;
  }
}
function renderFullCaps(){
  const s=schools[school];
  document.getElementById('capsTitle').textContent=`${s.name} - stat caps`;
  const table=document.getElementById('fullCapTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','180 gear','180 cap','180 lacking','190 gear','190 cap','190 lacking','Sakura gear','Sakura lacking','Extra needed*','Sakura extra*'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if([4,7,9,10].includes(i))th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  const i=school;
  const g0=capGearTotals(s,Array(slots.length).fill(0));
  const g1=capGearTotals(s,Array(slots.length).fill(1));
  const gs=capGearTotals(s,Array(slots.length).fill(2));
  const addTd=(tr,text,cls)=>{const td=tr.insertCell();if(cls)td.className=cls;td.textContent=text;return td;};
  for(const def of capDefs){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';th.textContent=def.label;tr.append(th);
    if(def.special==='pips'){
      addTd(tr,`${g0.Pips} / ${g0.Power}`);
      addTd(tr,'+1 / +1');
      addTd(tr,`${Math.max(0,1-g0.Pips)} / ${Math.max(0,1-g0.Power)}`);
      addTd(tr,`${g1.Pips} / ${g1.Power}`,'group-start');
      addTd(tr,'+1 / +1');
      addTd(tr,`${Math.max(0,1-g1.Pips)} / ${Math.max(0,1-g1.Power)}`);
      addTd(tr,`${gs.Pips} / ${gs.Power}`,'group-start');
      addTd(tr,`${Math.max(0,1-gs.Pips)} / ${Math.max(0,1-gs.Power)}`);
      cellNeedOnly(addTd(tr,'','group-start'),0,'');
      cellNeedOnly(addTd(tr,'','group-start'),0,'');
      continue;
    }
    const c0=capData[180][def.label][i],c1=capData[190][def.label][i];
    const a=g0[def.label],b=g1[def.label],sk=gs[def.label];
    addTd(tr,`${fmtNum(a)}${def.unit}`);
    addTd(tr,`${fmtNum(c0)}${def.unit}`);
    cellGap(addTd(tr,''),c0-a,def.unit);
    addTd(tr,`${fmtNum(b)}${def.unit}`,'group-start');
    addTd(tr,`${fmtNum(c1)}${def.unit}`);
    cellGap(addTd(tr,''),c1-b,def.unit);
    addTd(tr,`${fmtNum(sk)}${def.unit}`,'group-start');
    cellGap(addTd(tr,''),c1-sk,def.unit);
    const td=addTd(tr,'','group-start');
    cellNeedOnly(td,(c1-c0)-(b-a),def.unit);
    td.title=`cap ${fmtNum(c0)}${def.unit} to ${fmtNum(c1)}${def.unit}; gear ${fmtNum(a)}${def.unit} to ${fmtNum(b)}${def.unit}`;
    const tdSak=addTd(tr,'','group-start');
    cellNeedOnly(tdSak,(c1-c0)-(sk-a),def.unit);
    tdSak.title=`cap ${fmtNum(c0)}${def.unit} to ${fmtNum(c1)}${def.unit}; gear ${fmtNum(a)}${def.unit} to ${fmtNum(sk)}${def.unit}`;
  }
}
function renderBuilder(){
  const s=schools[school];
  document.getElementById('builderTitle').textContent=`${s.name} - build a set`;
  const picker=document.getElementById('piecePicker');
  picker.replaceChildren();
  slots.forEach((piece,pi)=>{
    const row=document.createElement('div');row.className='gear-pick';
    const label=document.createElement('span');label.textContent=piece;row.append(label);
    const levels=document.createElement('div');levels.className='gear-levels';
    [180,190,'Sakura'].forEach((level,li)=>{
      const button=document.createElement('button');button.type='button';button.textContent=level;
      button.setAttribute('aria-pressed',String(mix[s.name][pi]===li));
      button.setAttribute('aria-label',`${s.name} ${piece} ${level}`);
      button.onclick=()=>{mix[s.name][pi]=li;renderBuilder();};
      levels.append(button);
    });
    row.append(levels);picker.append(row);
  });
  const table=document.getElementById('builderTable');table.replaceChildren();
  const totals=builderTotals(s);
  const hr=table.createTHead().insertRow();
  for(const label of ['Stat','Full 180','Your mix','Diff']){const th=document.createElement('th');th.scope='col';th.textContent=label;hr.append(th);}
  const tbody=table.createTBody();
  for(const [key,unit] of overviewStats){
    const a=totals.old.get(key),b=totals.cur.get(key);
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';th.textContent=key;tr.append(th);
    if(a===undefined||b===undefined){for(let i=0;i<3;i++)tr.insertCell().textContent='-';continue;}
    const fmt=v=>`${v.toLocaleString('en-US')}${unit}`;
    tr.insertCell().textContent=fmt(a);
    tr.insertCell().textContent=fmt(b);
    const td=tr.insertCell();
    const d=b-a;
    const span=document.createElement('span');
    span.className='diff '+(d>0?'pos':d<0?'neg':'zero');
    span.textContent=`${d>0?'+':''}${d.toLocaleString('en-US')}${unit}`;
    td.append(span);
  }
  renderBuilderCaps(s);
}
function renderOverview(){
  const table=document.getElementById('overviewTable');
  table.replaceChildren();
  const hr=table.createTHead().insertRow();
  const corner=document.createElement('th');corner.scope='col';corner.textContent='Stat';hr.append(corner);
  for(const s of schools){const th=document.createElement('th');th.scope='col';th.textContent=s.name;hr.append(th);}
  const tbody=table.createTBody();
  const totals=schools.map(s=>fullSetTotals(s));
  for(const [key,unit] of overviewStats){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';th.textContent=key;tr.append(th);
    schools.forEach((s,i)=>{
      const [a,b,c]=totals[i].get(key)||[null,null,null];
      const td=tr.insertCell();
      if(a===null||b===null){td.textContent='-';return;}
      const d=b-a;
      const diff=document.createElement('span');
      diff.className='diff '+(d>0?'pos':d<0?'neg':'zero');
      diff.textContent=`${d>0?'+':''}${d.toLocaleString('en-US')}${unit}`;
      const range=document.createElement('span');range.className='range';
      range.textContent=`${a.toLocaleString('en-US')}${unit} to ${b.toLocaleString('en-US')}${unit}`;
      td.append(diff,range);
      if(c!==null&&c!==undefined){
        const sd=c-b;
        const sak=document.createElement('span');
        sak.className='range gear-sakura-diff '+(sd>0?'pos':sd<0?'neg':'zero');
        sak.textContent=`Sakura ${c.toLocaleString('en-US')}${unit} (${sd>0?'+':''}${sd.toLocaleString('en-US')}${unit} vs 190)`;
        td.append(sak);
      }
    });
  }
  renderCapOverview();
}
function renderCapOverview(){
  const table=document.getElementById('capTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  const corner=document.createElement('th');corner.scope='col';corner.textContent='Stat';hr.append(corner);
  for(const s of schools){const th=document.createElement('th');th.scope='col';th.textContent=s.name;hr.append(th);}
  const tbody=table.createTBody();
  const zeroPicks=Array(slots.length).fill(0),onePicks=Array(slots.length).fill(1),twoPicks=Array(slots.length).fill(2);
  const gear=schools.map(s=>({g180:capGearTotals(s,zeroPicks),g190:capGearTotals(s,onePicks),gSak:capGearTotals(s,twoPicks)}));
  for(const def of capDefs){
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';th.textContent=def.label;tr.append(th);
    schools.forEach((s,i)=>{
      const td=tr.insertCell();
      if(def.special==='pips'){
        const g0=gear[i].g180,g1=gear[i].g190,g2=gear[i].gSak;
        cellNeedOnly(td,0,'');
        const sub=document.createElement('span');sub.className='range';
        sub.textContent=`cap +1 / +1; gear ${g0.Pips} / ${g0.Power}`;
        const sak=document.createElement('span');sak.className='range';
        sak.textContent=`Sakura ${g2.Pips} / ${g2.Power}`;
        td.append(sub,sak);
        return;
      }
      const c0=capData[180][def.label][i],c1=capData[190][def.label][i];
      const g0=gear[i].g180[def.label],g1=gear[i].g190[def.label],g2=gear[i].gSak[def.label];
      const capRise=c1-c0,gearGain=g1-g0,need=capRise-gearGain;
      cellNeedOnly(td,need,def.unit);
      const sub=document.createElement('span');sub.className='range';
      sub.textContent=`cap ${signed(capRise)}${def.unit}; gear ${signed(gearGain)}${def.unit}`;
      const needSak=capRise-(g2-g0);
      const sak=document.createElement('span');
      sak.className='range gear-sakura-diff '+(needSak>0?'neg':needSak<0?'pos':'zero');
      sak.textContent=`Sakura: ${needSak>0?`Need +${fmtNum(needSak)}${def.unit}`:needSak<0?`Surplus ${fmtNum(-needSak)}${def.unit}`:'0 needed'}`;
      td.append(sub,sak);
      td.title=`${s.name} ${def.label}: ${fmtNum(c0)}${def.unit} to ${fmtNum(c1)}${def.unit} cap; full gear ${fmtNum(g0)}${def.unit} to ${fmtNum(g1)}${def.unit}; Sakura gear ${fmtNum(g2)}${def.unit}`;
    });
  }
}
function unitFor(label){
  return label.endsWith(' %')||label.startsWith('Damage')||/damage/.test(label)||label.endsWith('pierce')||label==='Pierce'||label==='Resist'?'%':'';
}
function renderSakura(){
  const s=schools[school],piece=slots[slot];
  const item=(sakuraGear[s.name]||[])[slots.indexOf(piece)];
  document.getElementById('sakuraTitle').textContent=`${s.name} - Sakura 190`;
  document.getElementById('name').textContent=item?`${item.name}  (${s.name} ${piece})`:`Sakura ${piece}`;
  const card=document.getElementById('sakuraCard');card.replaceChildren();
  if(item){
    const title=document.createElement('h3');title.textContent=item.name;card.append(title);
    const meta=document.createElement('p');meta.textContent=`${s.name} ${piece} - Level 190 Sakura gear`;card.append(meta);
    if(item.cards.length){
      const heading=document.createElement('h4');heading.textContent='Item Cards';
      const list=document.createElement('ul');
      item.cards.forEach(cardItem=>{
        const li=document.createElement('li');
        li.textContent=cardItem[1]?`${cardItem[0]} x${cardItem[1]}`:cardItem[0];
        list.append(li);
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
  const table=document.getElementById('sakuraTable');table.replaceChildren();
  const hr=table.createTHead().insertRow();
  ['Stat','180 Darkmoor','190 Ahamarra','Sakura 190','Sakura vs 190'].forEach((label,i)=>{
    const th=document.createElement('th');th.scope='col';th.textContent=label;if(i===3||i===4)th.className='group-start';hr.append(th);
  });
  const tbody=table.createTBody();
  for(const [label,a,b,c] of rowsFor(s,piece)){
    if((a||0)===0&&(b||0)===0&&(c||0)===0)continue;
    const tr=tbody.insertRow();
    const th=document.createElement('th');th.scope='row';th.textContent=label.replace(/ %$/,'');tr.append(th);
    const unit=unitFor(label);
    const fmt=v=>v===null||v===undefined?'-':`${v.toLocaleString('en-US')}${unit}`;
    [a,b,c].forEach(v=>tr.insertCell().textContent=fmt(v));
    const td=tr.insertCell();
    if(a===null||b===null||c===null||a===undefined||b===undefined||c===undefined){td.textContent='-';continue;}
    const d=c-b;
    const span=document.createElement('span');
    span.className='diff '+(d>0?'pos':d<0?'neg':'zero');
    span.textContent=`${d>0?'+':''}${d.toLocaleString('en-US')}${unit}`;
    td.append(span);
  }
}
function render(){
  tabs('views',['Piece comparison','Sakura 190','Full set overview','Build a set','Stat caps'],i=>{view=i;render()},view);
  const pieceView=view===0,sakuraView=view===1,overview=view===2,builder=view===3,caps=view===4;
  document.getElementById('schools').hidden=overview;
  for(const id of ['slots','name'])document.getElementById(id).hidden=overview||builder||caps;
  document.querySelector('.gear-workspace').hidden=overview||builder||caps||sakuraView;
  document.getElementById('sakura').hidden=!sakuraView;
  document.getElementById('overview').hidden=!overview;
  document.getElementById('builder').hidden=!builder;
  document.getElementById('caps').hidden=!caps;
  if(!overview)tabs('schools',schools.map(x=>x.name),i=>{school=i;render()},school);
  if(pieceView||sakuraView)tabs('slots',slots,i=>{slot=i;render()},slot);
  if(overview){renderOverview();return;}
  if(sakuraView){renderSakura();return;}
  if(builder){renderBuilder();return;}
  if(caps){renderFullCaps();return;}
  const s=schools[school],piece=slots[slot];
  document.getElementById('name').textContent=`${s.old} ${piece}  ->  ${s.new} ${piece}`;
  draw(document.getElementById('old'),images[0],s,180);
  draw(document.getElementById('new'),images[1],s,190);
  const box=document.getElementById('stats');box.replaceChildren();
  const title=document.createElement('h2');title.textContent=`${s.name} - ${piece}`;box.append(title);
  const table=document.createElement('table');
  table.innerHTML='<thead><tr><th>Stat</th><th>180</th><th>190</th><th>Diff</th></tr></thead><tbody></tbody>';
  for(const [label,a,b] of rowsFor(s,piece)){
    if((a||0)===0&&(b||0)===0)continue;
    const row=table.tBodies[0].insertRow();
    const unit=unitFor(label);
    [label.replace(/ %$/,''),a===null?'-':`${a}${unit}`,b===null?'-':`${b}${unit}`,a===null||b===null?'-':`${b-a>=0?'+':''}${b-a}${unit}`]
      .forEach(v=>row.insertCell().textContent=v);
  }
  box.append(table);
  if(piece==='Wand'){
    const note=document.createElement('p');note.textContent='School and universal damage/critical are combined.';box.append(note);
  }
}
document.getElementById('all180').onclick=()=>{mix[schools[school].name].fill(0);renderBuilder();};
document.getElementById('all190').onclick=()=>{mix[schools[school].name].fill(1);renderBuilder();};
document.getElementById('allSakura').onclick=()=>{mix[schools[school].name].fill(2);renderBuilder();};
images.forEach(img=>{img.onload=render;img.onerror=()=>{document.getElementById('stats').textContent='A source chart could not load.'}});render();
