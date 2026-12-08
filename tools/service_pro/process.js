'use strict';

const plant = (() => {
    const namespace='http://www.w3.org/2000/svg';
    const colors={hot:'#e38668',cold:'#5da5e8',liquid:'#dfb974',water:'#67bfb0',return:'#79a5cf',air:'#9eafbf'};
    const catalogue={
        compressor:['Kompressori','COMP 01',['rpm','hp_running_speed','compressor_frequency','hp_compressor_target_speed','invt_pout_power_kw','hp_discharge_temperature']],
        compressor2:['Kompressori 2','COMP 02',[]],
        evaporator:['Höyrystin','HX 01',['hp_evap_sat_temperature','evap','hp_low_pressure','low_pressure','hp_suction_temperature','suction','calculated_superheat']],
        condenser:['Lauhdutin','HX 02',['hp_cond_sat_temperature','bubble','hp_high_pressure','high_pressure','condenser_out','subcool_estimate']],
        expansion:['Paisuntaventtiili','EEV 01',['hp_eev_main_opening','eev','hp_main_eev_superheat_actual']],
        economizer:['Ekonomaiseri','EVI HX',['hp_evi_superheat_actual','hp_evi_superheat_target','hp_eev_aux_opening']],
        reversing:['Nelitieventtiili','RV 01',['hp_m0_defrost_venttiili']],
        fan:['Puhallin','FAN 01',['hp_fan_1_rpm_actual','hp_fan_1_rpm_target','hp_fan_1_speed_actual','fan_1_error']],
        pump:['Kiertovesipumppu','P 01',['hp_water_pump_flow','hp_pump_speed_rps','hp_water_pump_pwm','condenser_pump']],
        tank:['Varaaja','T 01',['hp_varaaja_lampotila','hp_puskuri_lampotila','dhw','hp_menovesi','supply']],
        ground:['Keruupiiri','BRINE',['brine_in','brine_out','brine_pump']],
        heater:['Sähkövastus','EH 01',['hp_electric_heater']],
        mix:['Sekoitusventtiili','MV 01',['ouman_16','ouman_15','ouman_9']],
        supply:['Menovesi','TS 01',['hp_menovesi','supply','ouman_9','water_power','mango_cop']],
        return:['Paluuvesi','TS 02',['hp_paluuvesi','return','water_delta']],
        outdoor:['Ulkolämpötila','TS 03',['hp_ulkolampotila','outdoor','ouman_10']],
        ahuFan:['Tuloilmapuhallin','SF 01',[]],
        extract:['Poistoilmapuhallin','EF 01',[]],
        filter:['Ilmansuodatin','F 01',[]],
        recovery:['Lämmöntalteenotto','HR 01',[]],
        supplyAir:['Tuloilma','SA 01',[]],
        exhaustAir:['Poistoilma','EA 01',[]]
    };
    let latest={},active='compressor',replay=false;
    const el=(tag,attrs={},content)=>{const n=document.createElementNS(namespace,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(content!=null)n.textContent=content;return n};
    function ink(target,tag,attrs,content){const item=el(tag,attrs,content);target.append(item);return item}
    function value(key) {
        const row=latest.map?.get(key);
        if(!row||row.value==null||!Number.isFinite(Number(row.value)))return null;
        if(['stale','invalid','sentinel','zero_ambiguous','unknown'].includes(row.quality))return null;
        const now=replay?latest.time:Date.now()/1000;
        const reported=row.reported_at ?? (row.updated ? Date.parse(row.updated)/1000:latest.time);
        if(!Number.isFinite(reported)||now-reported>300||reported-now>10)return null;
        if(!replay&&(!['live','snapshot'].includes(latest.status)||(!['mirror','ha'].includes(latest.transport)&&
                latest.status==='live'&&now-latest.time>90)))return null;
        return row;
    }
    function first(keys){return keys.map(value).find(Boolean)}
    function speed(key){return first(key)?.value ?? 0}
    function motion(){return !replay&&latest.mode!=='demo'&&latest.status==='live'}
    function path(svg,d,color,rate=0,dashed=false){
        ink(svg,'path',{d,fill:'none',stroke:'#090e13','stroke-width':15,'stroke-linejoin':'round'});
        ink(svg,'path',{d,fill:'none',stroke:colors[color],'stroke-width':8,'stroke-linejoin':'round',
                        ...(dashed?{'stroke-dasharray':'7 7'}:{})});
        if(rate>0&&motion())ink(svg,'path',{d,fill:'none',stroke:'#e1fffc','stroke-width':2,
            'stroke-dasharray':'12 12',class:'flow-overlay',style:'--rate:'+Math.max(.35,Math.min(4,2400/rate))+'s'});
    }
    function equipment(svg,key,x,y){
        const [name,tag,keys]=catalogue[key];
        const node=ink(svg,'g',{transform:'translate('+x+' '+y+')',class:'equipment',tabindex:'0',role:'button','aria-label':name});
        const panel=ink(node,'rect',{x:0,y:0,width:205,height:123,rx:10,fill:'#202e39',stroke:'#6f8998','stroke-width':1.5,class:'panel'});
        ink(node,'path',{d:'M0 29H205',stroke:'#45606f','stroke-width':1});
        ink(node,'text',{x:10,y:20,class:'tag'},tag);
        ink(node,'text',{x:10,y:113},name);
        const rotor=['compressor','compressor2','fan','ahuFan','extract','pump'].includes(key);
        const rates={compressor:speed(['rpm','hp_running_speed','compressor_frequency']),fan:speed(['hp_fan_1_rpm_actual','hp_fan_1_speed_actual']),pump:speed(['hp_pump_speed_rps'])};
        if(rotor){
            ink(node,'circle',{cx:39,cy:63,r:24,fill:'#101a22',stroke:'#869ba5','stroke-width':2});
            const group=ink(node,'g',{class:rates[key]>0&&motion()?'rotating':'',style:'--rate:'+Math.max(.26,Math.min(3,120/(rates[key]||1)))+'s'});
            for(let angle=0;angle<360;angle+=90)ink(group,'path',{d:'M39 61 Q47 44 54 50 Q58 58 42 65Z',fill:'#79a4b2',transform:'rotate('+angle+' 39 63)'});
            ink(group,'circle',{cx:39,cy:63,r:5,fill:'#d2e6eb'});
        }else if(['expansion','mix','reversing'].includes(key)){
            const open=first(key==='mix'?['ouman_16']:key==='expansion'?['eev']:[]);
            ink(node,'path',{d:'M16 49L62 78V49L16 78Z',fill:'#355465',stroke:'#a4bac4','stroke-width':2});
            ink(node,'path',{d:'M39 47V38M29 38H49',stroke:'#a4bac4','stroke-width':3,
                transform:open?.unit==='%'?'rotate('+Math.max(0,Math.min(90,open.value*.9))+' 39 63)':''});
        }else if(key==='tank'){
            ink(node,'rect',{x:25,y:37,width:29,height:53,rx:10,fill:'#15232e',stroke:'#91a9b5'});
            for(let ix=0;ix<3;ix++)ink(node,'path',{d:'M26 '+(50+ix*10)+'H53',stroke:[colors.hot,colors.liquid,colors.return][ix],'stroke-width':3});
        }else{
            ink(node,'rect',{x:17,y:39,width:46,height:47,rx:5,fill:'#192631',stroke:'#99acb4'});
            ink(node,'path',{d:'M24 50H53L27 60H53L27 70H53L25 79',fill:'none',stroke:key==='heater'?colors.hot:colors.water,'stroke-width':3});
        }
        const available=keys.map(value).filter(Boolean);
        if(available.length)available.slice(0,2).forEach((row,i)=>ink(node,'text',{x:76,y:54+i*22,class:'reading'},fmt(row.value,row.unit)));
        else ink(node,'text',{x:76,y:64,class:'tag'},'Ei mittausta');
        const click=()=>{active=key;detail();panel.scrollIntoView?.({block:'nearest'});};
        node.addEventListener('click',click);node.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();click();}});
    }
    function draw(snapshot, playback=false, container=$('plantDiagram')){
        replay=playback;
        latest={...snapshot,map:new Map([...(snapshot.rows||[]),...(snapshot.workbench_entities||[]),...(snapshot.mango_diagnostics||[])].map(r=>[r.key,r]))};
        const svg=container;
        svg.replaceChildren();
        const kind=val('plantType'), defrost=value('hp_m0_defrost_venttiili');
        const measuredFlow=speed(['hp_water_pump_flow']);
        const returning=defrost?.value===1;
        const grid=ink(svg,'g',{stroke:'#23313b','stroke-width':1,opacity:.6,'aria-hidden':'true'});
        for(let x=20;x<1240;x+=40)ink(grid,'path',{d:'M'+x+' 0V650'});
        for(let y=20;y<650;y+=40)ink(grid,'path',{d:'M0 '+y+'H1240'});
        if(kind==='ahu'){
            [[95,114],[505,114],[915,114]].forEach(([x,y],i)=>equipment(svg,['filter','recovery','ahuFan'][i],x,y));
            [[95,405],[505,405],[915,405]].forEach(([x,y],i)=>equipment(svg,['exhaustAir','extract','supplyAir'][i],x,y));
            path(svg,'M300 176H505M710 176H915M300 467H505M710 467H915','air');
        }else if(kind==='tank'||kind==='mix'){
            path(svg,'M300 178H520M725 178H940M1040 240V473H720M515 473H300','water',measuredFlow);
            equipment(svg,'supply',95,116);equipment(svg,'pump',520,116);
            equipment(svg,kind==='tank'?'tank':'mix',940,116);
            equipment(svg,kind==='tank'?'heater':'tank',515,412);equipment(svg,'return',95,412);
        }else{
            path(svg,'M329 174H505M710 174H892M995 235V468H710M505 468H329M225 406V235',
                 returning?'cold':'hot');
            path(svg,'M995 235V468H710',returning?'hot':'liquid');
            path(svg,'M505 468H329M225 406V235',returning?'liquid':'cold');
            if(kind==='air'||kind==='evi'||kind==='ground'||kind==='tandem')
                path(svg,'M1097 174H1170V328H1100M895 390H810V540H995V530','water',measuredFlow);
            equipment(svg,'evaporator',124,112);equipment(svg,'compressor',505,112);equipment(svg,'condenser',892,112);
            equipment(svg,'expansion',505,406);
            equipment(svg,kind==='ground'?'ground':kind==='single'?'outdoor':'fan',124,406);
            if(kind==='evi'||kind==='tandem'){
                path(svg,'M608 406V358H400V250H505','liquid',0,true);
                equipment(svg,kind==='evi'?'economizer':'compressor2',355,253);
            }else if(kind==='air')equipment(svg,'reversing',539,258);
            if(kind!=='single'){equipment(svg,'pump',895,268);equipment(svg,'supply',895,526);}
        }
        if(container===$('plantDiagram')){
            $('processQuality').textContent=playback?'Tallenteen toisto · '+new Date(snapshot.time*1000).toLocaleString():
                latest.mode==='demo'?'Simulated · prosessi paikallaan':
                'Sulatustila '+(defrost==null?'tuntematon':returning?'aktiivinen':'pois')+
                ' · virtaama '+(measuredFlow>0?fmt(measuredFlow,'L/h'):'ei hyväksyttyä virtausta');
            detail();
        }
    }
    function detail(){
        const [name,,keys]=catalogue[active];
        const list=$('componentDetails');
        const title=text('h3',name);
        const metrics=text('div','','scada-metrics');
        keys.map(value).filter(Boolean).forEach(row=>metrics.append(metric(row.label,fmt(row.value,row.unit),row.quality||'Calculated')));
        const show=text('button','Avaa komponentin mittaushistoria');
        show.onclick=()=>window.scada.useSeries(keys.filter(key=>latest.map.has(key)));
        list.replaceChildren(title,metrics,show);
    }
    function metric(label,value,quality){
        const card=text('div','','metric');
        card.append(text('small',label),text('div',value,'value'),text('small',quality||''));
        return card;
    }
    return {draw,metric};
})();
