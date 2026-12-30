const form = document.querySelector('.input-groups');
const inputPanel = document.getElementById('input-panel');
const number = (name, fallback) => {
  const el = form.querySelector(`[name="${name}"]`);
  const v = el ? Number(el.value) : fallback;
  return Number.isFinite(v) ? v : fallback;
};
const value = (name) => form.querySelector(`[name="${name}"]`)?.value;
const fmt = (n, digits=1) => Number(n).toLocaleString('en-US', {maximumFractionDigits:digits, minimumFractionDigits:digits});
const integer = (n) => Math.round(n).toLocaleString('en-US');
const clampPositive = (n, floor=1e-9) => Math.max(n, floor);
const set = (id, text) => { const el=document.getElementById(id); if(el) el.textContent=text; };
const saved = JSON.parse(localStorage.getItem('transformer-design-inputs') || '{}');
for(const el of form.querySelectorAll('input, select')) if(saved[el.name] !== undefined) el.value=saved[el.name];

function calculate(){
  const kva=number('kva',100), phases=Math.max(1,Number(value('phases'))||3), hvV=number('hvVoltage',11000), lvV=number('lvVoltage',433), f=number('frequency',50), targetB=number('flux',1.6), n2=clampPositive(number('lvTurns',76));
  const hvFactor=phases===1?1:(value('hvConnection')==='Star'?Math.sqrt(3):1), lvFactor=phases===1?1:(value('lvConnection')==='Star'?Math.sqrt(3):1);
  const hvPh=hvV/hvFactor, lvPh=lvV/lvFactor, et=lvPh/n2;
  const stackFactor=clampPositive(number('stackFactor',.97)), roundFactor=clampPositive(number('roundFactor',.935));
  const targetArea=et*1e6/(4.44*clampPositive(f)*targetB*stackFactor), coreD=Math.round(Math.sqrt(4*targetArea/(Math.PI*roundFactor)));
  let widths=String(value('stepWidths')||'').split(',').map(s=>Number(s.trim())).filter(x=>Number.isFinite(x)&&x>0&&x<coreD).sort((a,b)=>b-a);
  if(!widths.length) widths=[.965,.921,.877,.789,.702,.614,.526,.439,.351].map(r=>Math.round(r*coreD)).filter(w=>w<coreD);
  let prev=0; const stacks=widths.map(w=>{const h=Math.sqrt(Math.max(coreD*coreD-w*w,0));const k=prev?h-prev:h;prev=h;return k;});
  const gross=widths.reduce((s,w,i)=>s+w*stacks[i],0), net=gross*stackFactor, actualB=et*1e6/(4.44*clampPositive(f)*clampPositive(net));
  const windowH=number('windowHeight',490), hvBuild=number('hvBuild',35), lvBuild=number('lvBuild',21), coreLvGap=number('coreLvGap',3), lvHvGap=number('lvHvGap',10), phaseGap=number('phaseGap',13);
  const lvID=coreD+2*coreLvGap, lvOD=lvID+2*lvBuild, hvID=lvOD+2*lvHvGap, hvOD=hvID+2*hvBuild, limbCentre=hvOD+phaseGap;
  const lvTurnsLayer=number('lvTurnsLayer',38), lvStripWidth=number('lvStripWidth',11), lvExtra=number('lvExtraTurns',2), lvPacking=number('lvPacking',5);
  const lvAxial=(lvTurnsLayer+lvExtra)*(lvStripWidth+number('lvCover',.4)+number('lvStripGap',.1))+2*lvPacking;
  const hvCoils=Math.max(1,Math.round(number('hvCoils',4))), hvCoilLength=number('hvCoilLength',104), coilGap=number('coilGap',7), tapGap=number('tapGap',10);
  const hvAxial=hvCoils*hvCoilLength+Math.max(0,hvCoils-2)*coilGap+(hvCoils>1?tapGap:0);
  const hvNormalTurns=Math.round(hvPh/lvPh*n2), hvTurns=Math.round(hvNormalTurns*(1+number('tap',5)/100));
  let lvLine,lvI,hvLine,hvI;
  if(phases===1){lvLine=kva*1000/clampPositive(lvV);hvLine=kva*1000/clampPositive(hvV);lvI=lvLine;hvI=hvLine;}
  else {lvLine=kva*1000/(Math.sqrt(3)*clampPositive(lvV));hvLine=kva*1000/(Math.sqrt(3)*clampPositive(hvV));lvI=value('lvConnection')==='Star'?lvLine:lvLine/Math.sqrt(3);hvI=value('hvConnection')==='Star'?hvLine:hvLine/Math.sqrt(3);}
  const lvBareArea=clampPositive(number('lvArea',97.28)), hvArea=Math.PI*number('hvWire',1.7)**2/4;
  const lvCd=lvI/lvBareArea, hvCd=hvI/clampPositive(hvArea);
  const coreVolume=phases===1 ? 2*net*windowH+2*net*(limbCentre+widths[0]) : 3*net*windowH+2*net*(2*limbCentre+widths[0]);
  const coreMass=coreVolume*number('coreDensity',7.65)*1e-6;
  const rho=number('resistivity',.0345), lvLen=Math.PI*(lvID+lvOD)/2*n2, hvLen=Math.PI*(hvID+hvOD)/2*hvNormalTurns;
  const rLV=lvLen*rho*1e-3/lvBareArea, rHV=hvLen*rho*1e-3/clampPositive(hvArea);
  const pLV=phases*lvI*lvI*rLV, pHV=phases*hvI*hvI*rHV, stray=kva*number('stray',1), pLoad=Math.max(0,pLV+pHV+stray);
  const b1=number('coreB1',1.6), b2=Math.max(number('coreB2',1.8),b1+.0001), loss1=clampPositive(number('coreLoss1',1)), loss2=clampPositive(number('coreLoss2',1.9));
  const coreExponent=Math.log(loss2/loss1)/Math.log(b2/b1), lossMultiplier=1+Math.max(0,number('coreHandling',25))/100;
  const pCore=coreMass*loss1*(clampPositive(actualB)/clampPositive(b1))**coreExponent*lossMultiplier;
  const pCore112=coreMass*loss1*(clampPositive(actualB*1.125)/clampPositive(b1))**coreExponent*lossMultiplier;
  const mB1=number('magB1',1.6),mB2=Math.max(number('magB2',1.8),mB1+.0001),magExp=Math.log(clampPositive(number('mag2',7))/clampPositive(number('mag1',1.6)))/Math.log(mB2/mB1);
  function noLoad(flux,voltageScale,loss){const va=number('mag1',1.6)*(clampPositive(flux)/clampPositive(mB1))**magExp;const im=va*coreMass/(phases*clampPositive(lvPh*voltageScale))*(1+Math.max(0,number('magHandling',200))/100);const ia=loss/(phases*clampPositive(lvPh*voltageScale));return Math.hypot(im,ia);}
  const i0=noLoad(actualB,1,pCore), i0112=noLoad(actualB*1.125,1.125,pCore112), rPct=pLoad/clampPositive(kva*1000)*100;
  const meanD=((lvID+lvOD)/2+(hvID+hvOD)/2)/2, meanAxial=Math.max((lvAxial+hvAxial)/2,1e-6);
  const reactance=7.91*f*lvI*n2*n2*Math.PI*meanD/(clampPositive(lvPh*meanAxial))*((lvHvGap/10)+(lvBuild/10+hvBuild/10)/3)*1e-6;
  const impedance=Math.hypot(rPct,reactance);
  function efficiency(load,pf){const out=kva*load*pf;return 100*out/clampPositive(out+pCore/1000+load*load*pLoad/1000);}
  const maxLoad=Math.sqrt(Math.max(0,pCore)/clampPositive(pLoad)), maxEff=efficiency(maxLoad,1);
  const tankL=2*limbCentre+hvOD+2*number('tankEnd',25), tankW=hvOD+2*number('tankSide',40), tankH=number('tankBottom',40)+windowH+2*widths[0]+number('tankCover',40);
  const tankArea=2*(tankL*tankW+tankL*tankH+tankW*tankH)/1e6, radArea=Math.max(0,(pCore+pLoad)/clampPositive(number('tankDissipation',500))-tankArea);
  return {kva,phases,hvV,lvV,f,hvPh,lvPh,et,targetB,actualB,coreD,windowH,widths,stacks,gross,net,stackFactor,coreMass,lvID,lvOD,hvID,hvOD,limbCentre,lvBuild,hvBuild,lvAxial,hvAxial,n2,hvNormalTurns,hvTurns,lvI,hvI,lvLine,hvLine,lvCd,hvCd,rLV,rHV,pLV,pHV,stray,pLoad,pCore,pCore112,i0,i0112,rPct,reactance,impedance,efficiency,maxLoad,maxEff,tankL,tankW,tankH,tankArea,radArea};
}

function renderResults(d){
  set('rating-label',`${fmt(d.kva,0)} kVA`);set('metric-ratio',`${fmt(d.hvV,0)} / ${fmt(d.lvV,0)} V`);set('metric-et',`${fmt(d.et,2)} V/turn`);set('metric-flux',`${fmt(d.actualB,2)} T`);set('metric-eff',`${fmt(d.efficiency(1,1),1)}%`);
  set('core-diameter',`${fmt(d.coreD,0)} mm`);set('window-height',`${fmt(d.windowH,0)} mm`);set('core-weight',`${fmt(d.coreMass,0)} kg`);set('gross-area',`${fmt(d.gross/100,2)} cm²`);set('net-area',`${fmt(d.net/100,2)} cm²`);set('stack-factor',fmt(d.stackFactor,3));
  set('lv-current',`${fmt(d.lvI,1)} A`);set('lv-turns-out',integer(d.n2));set('lv-diameters',`${fmt(d.lvID,0)} × ${fmt(d.lvOD,0)} mm`);set('lv-build-out',`${fmt(d.lvBuild,0)} mm`);set('lv-density',`${fmt(d.lvCd,2)} A/mm²`);
  set('hv-current',`${fmt(d.hvI,2)} A`);set('hv-turns-out',integer(d.hvTurns));set('hv-diameters',`${fmt(d.hvID,0)} × ${fmt(d.hvOD,0)} mm`);set('hv-build-out',`${fmt(d.hvBuild,0)} mm`);set('hv-density',`${fmt(d.hvCd,2)} A/mm²`);
  set('core-loss-out',`${fmt(d.pCore,0)} W`);set('load-loss-out',`${fmt(d.pLoad,0)} W`);set('impedance-out',`${fmt(d.impedance,2)}%`);set('max-eff-out',`${fmt(d.maxEff,2)}%`);set('max-eff-load',`at ${fmt(d.maxLoad*100,1)}% load`);
  const resultRows=[['HV phase voltage',`${fmt(d.hvPh,2)} V`],['LV phase voltage',`${fmt(d.lvPh,2)} V`],['Voltage per turn',`${fmt(d.et,4)} V/turn`],['Core diameter / window',`${fmt(d.coreD,0)} / ${fmt(d.windowH,0)} mm`],['Calculated flux density',`${fmt(d.actualB,3)} T`],['Core mass estimate',`${fmt(d.coreMass,2)} kg`],['LV / HV phase current',`${fmt(d.lvI,2)} / ${fmt(d.hvI,2)} A`],['LV / HV phase turns',`${integer(d.n2)} / ${integer(d.hvTurns)} turns`],['LV winding resistance',`${fmt(d.rLV,5)} Ω/phase`],['HV winding resistance',`${fmt(d.rHV,4)} Ω/phase`],['LV / HV winding loss',`${fmt(d.pLV,1)} / ${fmt(d.pHV,1)} W`],['No-load current',`${fmt(d.i0,2)} A · ${fmt(d.i0/d.lvLine*100,2)}%`],['No-load current @ 112.5% V',`${fmt(d.i0112,2)} A · ${fmt(d.i0112/d.lvLine*100,2)}%`],['Resistance / reactance',`${fmt(d.rPct,3)} / ${fmt(d.reactance,3)}%`],['Tank inside dimensions',`${fmt(d.tankL,0)} × ${fmt(d.tankW,0)} × ${fmt(d.tankH,0)} mm`],['Radiator area estimate',`${fmt(d.radArea,3)} m²`]];
  document.getElementById('result-grid').innerHTML=resultRows.map(([k,v])=>`<div class="result-item"><span>${k}</span><b>${v}</b></div>`).join('');
  document.getElementById('step-rows').innerHTML=d.widths.map((w,i)=>`<tr><td>${String(i+1).padStart(2,'0')}</td><td>${fmt(w,0)} mm</td><td>${fmt(d.stacks[i],2)} mm</td><td>${fmt(w*d.stacks[i],1)} mm²</td></tr>`).join('');
  const coilRows=[
    ['Core Diameter',`${fmt(d.coreD/2,1)} × 2`,fmt(d.coreD/2,1),'—',fmt(d.coreD,1)],
    ['Radial Gap (Core to LV)',`+ ${fmt(d.lvID/2-d.coreD/2,1)}`,fmt(d.lvID/2,1),`+ ${fmt((d.lvID-d.coreD)/2,1)} × 2`,fmt(d.lvID,1)],
    ['LV Coil Inside Diameter',`${fmt(d.lvID/2,1)} × 2`,fmt(d.lvID/2,1),'—',fmt(d.lvID,1)],
    ['Radial Build of LV Coil',`+ ${fmt(d.lvBuild,1)}`,fmt(d.lvOD/2,1),`+ ${fmt(d.lvBuild,1)} × 2`,fmt(d.lvOD,1)],
    ['LV Coil Outside Diameter',`${fmt(d.lvOD/2,1)} × 2`,fmt(d.lvOD/2,1),'—',fmt(d.lvOD,1)],
    ['Radial Gap (LV to HV)',`+ ${fmt(d.hvID/2-d.lvOD/2,1)}`,fmt(d.hvID/2,1),`+ ${fmt((d.hvID-d.lvOD)/2,1)} × 2`,fmt(d.hvID,1)],
    ['HV Coil Inside Diameter',`${fmt(d.hvID/2,1)} × 2`,fmt(d.hvID/2,1),'—',fmt(d.hvID,1)],
    ['Radial Build of HV Coil',`+ ${fmt(d.hvBuild,1)}`,fmt(d.hvOD/2,1),`+ ${fmt(d.hvBuild,1)} × 2`,fmt(d.hvOD,1)],
    ['HV Coil Outside Diameter',`${fmt(d.hvOD/2,1)} × 2`,fmt(d.hvOD/2,1),'—',fmt(d.hvOD,1)],
    ['Gap between HV limbs','—','—',`+ ${fmt(number('phaseGap',13),1)}`,fmt(d.limbCentre,1)],
    ['Core Limb Centre','—','—','—',fmt(d.limbCentre,1)],
    ['HV Winding Length (Coils + gaps)','—','—','—',fmt(d.hvAxial,1)],
    ['Core Window Height (Hw)','—','—','—',fmt(d.windowH,1)]
  ];
  document.getElementById('coil-rows').innerHTML=coilRows.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join('')}</tr>`).join('');
  set('design-core-loss',`${fmt(d.pCore,1)} W`);set('design-load-loss',`${fmt(d.pLoad,1)} W`);set('design-impedance',`${fmt(d.impedance,3)}%`);set('design-max-eff',`${fmt(d.maxEff,2)}% at ${fmt(d.maxLoad*100,1)}% load`);
  drawChart(d);drawCore(d);drawWinding(d);
}
function drawChart(d){
  const svg=document.getElementById('eff-chart'), W=640,H=220,L=42,R=12,T=10,B=30, x0=L,x1=W-R,y0=H-B,y1=T;
  const yMin=95,yMax=100, X=q=>x0+q*(x1-x0), Y=v=>y0-(v-yMin)/(yMax-yMin)*(y0-y1);
  let s=''; for(let v=95;v<=100;v++){const y=Y(v);s+=`<line x1="${x0}" y1="${y}" x2="${x1}" y2="${y}" stroke="#e8ede9"/><text x="${x0-8}" y="${y+3}" text-anchor="end" font-size="9" fill="#9ba59d">${v}%</text>`;}for(let q=0;q<=1;q+=.2){const x=X(q);s+=`<line x1="${x}" y1="${y1}" x2="${x}" y2="${y0}" stroke="#f0f3f0"/><text x="${x}" y="${H-8}" text-anchor="middle" font-size="9" fill="#9ba59d">${Math.round(q*100)}%</text>`;}
  for(const [pf,color] of [[1,'#497fb6'],[.8,'#d98d5b']]){let points=[];for(let q=.05;q<=1.0001;q+=.02)points.push(`${X(q)},${Y(d.efficiency(q,pf))}`);s+=`<polyline points="${points.join(' ')}" fill="none" stroke="${color}" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>`;}
  s+=`<line x1="${X(d.maxLoad)}" y1="${y1}" x2="${X(d.maxLoad)}" y2="${y0}" stroke="#87958b" stroke-dasharray="4 4"/><text x="${x0}" y="${H-1}" font-size="8" fill="#9ba59d">LOAD</text>`;svg.innerHTML=s;
}
function drawCore(d){
  const svg=document.getElementById('core-svg'), W=480,H=270,cy=128,limbW=34,halfStep=d.widths[0]/2||50,spacing=Math.min(140,Math.max(92,halfStep*.75));let s=`<defs><marker id="arr" markerWidth="6" markerHeight="6" refX="3" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6" fill="none" stroke="#637369"/></marker></defs>`;
  const left=130-spacing,right=350+spacing,top=48,bottom=208;s+=`<path d="M${left} ${top} H${right} V${top+24} H${left} Z M${left} ${bottom-24} H${right} V${bottom} H${left} Z" fill="#8a9b90" stroke="#344a3b" stroke-width="1.4" fill-rule="evenodd"/>`;
  const centers=d.phases===1?[240]:[130,240,350];for(const x of centers){s+=`<rect x="${x-limbW/2}" y="${top+24}" width="${limbW}" height="${bottom-top-48}" fill="#879a8d" stroke="#344a3b" stroke-width="1.2"/><rect x="${x-48}" y="${cy-53}" width="96" height="106" rx="18" fill="none" stroke="#ce8053" stroke-width="3"/><rect x="${x-33}" y="${cy-38}" width="66" height="76" rx="13" fill="none" stroke="#4d83af" stroke-width="2"/>`;}
  s+=`<line x1="${centers[0]}" y1="230" x2="${centers[centers.length-1]}" y2="230" stroke="#637369" marker-start="url(#arr)" marker-end="url(#arr)"/><text x="240" y="248" text-anchor="middle" font-size="10" fill="#637369">Limb centres · ${fmt(d.limbCentre,0)} mm</text><text x="240" y="24" text-anchor="middle" font-size="9" fill="#758078">Core limbs with LV inner and HV outer windings</text>`;svg.innerHTML=s;
}
function drawWinding(d){
  const svg=document.getElementById('winding-svg'), cx=240,cy=135;const scale=Math.min(94/(d.hvOD/2),1);const radii=[[d.coreD/2,'#687b6e','Core'],[d.lvID/2,'#4d83af','LV inside'],[d.lvOD/2,'#4d83af','LV outside'],[d.hvID/2,'#ce8053','HV inside'],[d.hvOD/2,'#ce8053','HV outside']];let s='<defs><marker id="wind-arr" markerWidth="6" markerHeight="6" refX="3" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6" fill="none" stroke="#637369"/></marker></defs>';for(const [r,c,label] of radii){s+=`<circle cx="${cx}" cy="${cy}" r="${Math.max(1,r*scale)}" fill="none" stroke="${c}" stroke-width="${label.includes('outside')?'2.5':'1.2'}" ${label.includes('inside')?'stroke-dasharray="4 3"':''}/>`;}s+=`<text x="${cx}" y="252" text-anchor="middle" font-size="9" fill="#758078">Core → LV coil → HV coil · all dimensions in mm</text>`;let y=30;for(const [label,v] of [['Core diameter',d.coreD],['LV ID / OD',`${fmt(d.lvID,0)} / ${fmt(d.lvOD,0)}`],['HV ID / OD',`${fmt(d.hvID,0)} / ${fmt(d.hvOD,0)}`]]){s+=`<text x="372" y="${y}" font-size="8" fill="#758078">${label}</text><text x="372" y="${y+13}" font-size="10" font-weight="600" fill="#26382c">${typeof v==='number'?fmt(v,0):v} mm</text>`;y+=48;}s+=`<line x1="${cx-100}" y1="${cy}" x2="${cx+100}" y2="${cy}" stroke="#8a978d" stroke-width=".8" marker-start="url(#wind-arr)" marker-end="url(#wind-arr)"/>`;svg.innerHTML=s;
}

function recalculate(){
  try{const values={};for(const el of form.querySelectorAll('input,select')) values[el.name]=el.value;localStorage.setItem('transformer-design-inputs',JSON.stringify(values));const d=calculate();renderResults(d);document.getElementById('toast').textContent='Design recalculated from current inputs';document.getElementById('toast').classList.add('show');clearTimeout(window.toastTimeout);window.toastTimeout=setTimeout(()=>document.getElementById('toast').classList.remove('show'),1500);}catch(err){console.error(err);document.getElementById('toast').textContent='Check the inputs and try again';document.getElementById('toast').classList.add('show');setTimeout(()=>document.getElementById('toast').classList.remove('show'),1800);}
}
form.addEventListener('input',()=>{clearTimeout(window.calcTimeout);window.calcTimeout=setTimeout(recalculate,160);});form.addEventListener('change',recalculate);
document.getElementById('apply-btn').addEventListener('click',recalculate);
document.getElementById('reset-btn').addEventListener('click',()=>{localStorage.removeItem('transformer-design-inputs');location.reload();});
document.getElementById('export-btn').addEventListener('click',()=>window.print());
document.getElementById('collapse-inputs').addEventListener('click',()=>inputPanel.classList.toggle('collapsed'));
document.querySelectorAll('.app-tab').forEach(tab=>tab.addEventListener('click',()=>{
  document.querySelectorAll('.app-tab').forEach(other=>other.classList.toggle('active',other===tab));
  document.querySelectorAll('.tab-view').forEach(view=>view.classList.toggle('active',view.dataset.tabView===tab.dataset.tab));
}));
document.getElementById('theme-btn').addEventListener('click',e=>{
  document.body.classList.toggle('dark-theme');
  e.currentTarget.textContent=document.body.classList.contains('dark-theme')?'☀️ Light Mode':'🌙 Dark Mode';
});
const modelSvg=document.getElementById('model-svg'), modelGroup=modelSvg.querySelector('.model-group');
let dragging=false,lastX=0,lastY=0,rotX=0,rotY=0;
modelSvg.addEventListener('pointerdown',e=>{dragging=true;lastX=e.clientX;lastY=e.clientY;modelSvg.setPointerCapture(e.pointerId);});
modelSvg.addEventListener('pointermove',e=>{if(!dragging)return;rotY+=(e.clientX-lastX)*.45;rotX-=(e.clientY-lastY)*.35;lastX=e.clientX;lastY=e.clientY;modelGroup.style.transform=`perspective(900px) rotateX(${rotX}deg) rotateY(${rotY}deg)`;});
modelSvg.addEventListener('pointerup',()=>dragging=false);modelSvg.addEventListener('pointercancel',()=>dragging=false);
recalculate();
