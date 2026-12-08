'use strict';

const trendDesk=(()=>{
    const presets={
        'Kompressori ja sähköteho':['hp_running_speed','rpm','mango_grid_input_kw'],
        'Lämpöteho ja COP':['water_power','mango_cop'],
        'Kuuma- ja imukaasu':['hp_discharge_temperature','hp_suction_temperature','discharge','suction'],
        'Höyrystyminen ja lauhtuminen':['hp_evap_sat_temperature','hp_cond_sat_temperature','evap','bubble'],
        'Korkea- ja matalapaine':['hp_high_pressure','hp_low_pressure','high_pressure','low_pressure'],
        'Tulistus ja tavoite':['calculated_superheat','hp_main_eev_superheat_actual','hp_evi_superheat_target'],
        'EEV-avaukset':['hp_eev_main_opening','hp_eev_aux_opening','eev'],
        'Meno- ja paluuvesi':['hp_menovesi','hp_paluuvesi','supply','return'],
        'Vesivirtaama ja lämpötilaero':['hp_water_pump_flow','water_delta'],
        'Keruupiiri':['brine_in','brine_out','Keruun ΔT'],
        'Puhaltimien nopeudet':['hp_fan_1_rpm_actual','hp_fan_1_rpm_target','hp_fan_2_rpm_actual'],
        'Sulatusjaksot':['hp_m0_defrost_venttiili','hp_fin_temperature','hp_running_speed'],
        'Käynnistykset ja pysäytykset':['hp_running_speed','hp_m0_kompressori_rele','compressor_frequency'],
        'Lämpökäyrä ja menovesi':['target_supply','hp_ohjauslampotila_modbus','hp_menovesi','supply'],
        'Sähköverkon kuormat':['mango_grid_input_kw','hp_module_current','hp_output_current'],
    };
    const palette=['#66dfce','#f7a878','#90b3fe','#cbaaec','#ebd778','#ec7e99','#99d18b'];
    let graph,latest,requesting=false,zoom,signature='',drawnStart;
    const timestampOf=id=>{const value=val(id);return value?new Date(value).getTime()/1000:null;};
    function query(session=val('trendSession')||state.session){
        return {session,keys:window.scada.selection().slice(0,12),from:timestampOf('trendFrom'),to:timestampOf('trendTo')};
    }
    function config(result,compare,styles){
        const units=[...new Set(result.series.filter(s=>s.points.some(p=>p[1]!==null)).map(s=>s.unit||'tila'))];
        const assigned=units.length?units:['tila'];
        const series=[];
        const keys=new Map(result.series.map((s,i)=>[s.key,i]));
        function add(line,overlay=false){
            const unit=line.unit||'tila';
            const index=assigned.indexOf(unit);
            if(index<0||!line.points.some(p=>p[1]!==null))return;
            const relative=overlay&&drawnStart!=null?drawnStart-line.points[0][0]:0;
            const style=styles[line.key]||{};
            const color=style.color||palette[(keys.get(line.key)||0)%palette.length];
            series.push({name:line.label+(overlay?' (vertailujakso)':''),
                id:line.key+(overlay?'_baseline':''),type:'line',symbol:'none',sampling:'none',connectNulls:false,
                lineStyle:{color,type:overlay?'dashed':style.type||'solid',width:overlay?1.5:2},
                itemStyle:{color},yAxisIndex:index,data:line.points.map(p=>[Math.round((p[0]+relative)*1000),p[1],p[0],p[2]])});
        }
        result.series.forEach(line=>add(line));
        compare?.series.forEach(line=>add(line,true));
        if(series.length&&result.events.length)series[0].markLine={symbol:'none',silent:true,label:{show:false},
            data:result.events.map(event=>({xAxis:Math.round(event.time*1000),name:event.name,
                                           lineStyle:{color:'#b09e74',type:'dotted'}}))};
        return {animation:false,backgroundColor:'#101820',color:palette,textStyle:{color:'#ced9df'},
            legend:{type:'scroll',top:6,textStyle:{color:'#ced9df'}},
            grid:{left:60,right:Math.max(28,(assigned.length-1)*63+30),top:66,bottom:78},
            tooltip:{trigger:'axis',renderMode:'richText',formatter(params){
                if(!params.length)return '';
                return params.map(p=>p.seriesName+'  '+(p.value[1]===null?'—':fmt(p.value[1],series[p.seriesIndex]&&assigned[series[p.seriesIndex].yAxisIndex]))+
                    '  '+new Date(p.value[2]*1000).toLocaleString('fi-FI')).join('\n');
            }},
            xAxis:{type:'time',axisLabel:{color:'#a9bac5'}},
            yAxis:assigned.map((name,i)=>({type:'value',name,scale:true,position:i?'right':'left',offset:i?63*(i-1):0,
                                            axisLabel:{color:'#b8ccd5'},splitLine:{show:i===0,lineStyle:{color:'#2d3f4c'}}})),
            dataZoom:[{type:'inside',...(zoom||{})},{type:'slider',bottom:14,...(zoom||{})}],series};
    }
    function stats(result){
        $('trendStats').replaceChildren(...result.series.map(s=>{
            const stats=s.statistics;
            const row=document.createElement('tr');
            row.append(...[s.label,stats.count,fmt(stats.minimum,s.unit),fmt(stats.maximum,s.unit),
                fmt(stats.average,s.unit),fmt(stats.deviation,s.unit)].map(x=>text('td',x)));
            return row;
        }));
    }
    async function refresh(){
        if(requesting)return;
        requesting=true;
        try{
            const settings=query(), compareSession=val('trendCompare');
            if(!settings.session||!settings.keys.length){
                $('trendStatus').textContent='Valitse tallenne ja mittaussarjat Device Explorerista.';
                graph?.clear();latest=null;
                return;
            }
            if(typeof echarts==='undefined')throw Error('Paikallinen ECharts-kirjasto puuttuu paketista.');
            const requests=[api('/api/trend',settings)];
            if(compareSession)requests.push(api('/api/trend',{session:compareSession,keys:settings.keys}));
            const [result,comparison]=await Promise.all(requests);
            const next=JSON.stringify({...settings,compareSession});
            if(next!==signature)zoom=undefined;
            signature=next;
            drawnStart=result.series.find(s=>s.points.length)?.points[0]?.[0];
            latest=result;
            if(!graph){
                graph=echarts.init($('trendChart'),null,{renderer:'svg'});
                graph.on('datazoom',event=>{
                    const info=event.batch?.[0]||event;
                    zoom={start:info.start,end:info.end};
                });
                new ResizeObserver(()=>graph.resize()).observe($('trendChart'));
            }
            graph.setOption(config(result,comparison,window.scada.prefs().styles||{}),true);
            graph.resize();
            stats(result);
            $('trendStatus').textContent=result.count+' otosta · puuttuvat mittaukset näkyvät katkoksina'+
                (result.stride>1?' · kuvaajaa harvennettu, tilastot koko aineistosta':'')+
                (comparison?' · vertailujakson alku kohdistettu valittuun jaksoon':'');
        }catch(error){$('trendStatus').textContent=error.message;}finally{requesting=false;}
    }
    function sync(){
        const templates={...presets,...window.scada.prefs().templates};
        const previous=val('trendTemplate');
        $('trendTemplate').replaceChildren(...Object.keys(templates).map(name=>window.scada.option(name,name)));
        if(templates[previous])$('trendTemplate').value=previous;
        $('trendStyles').replaceChildren(...window.scada.selection().slice(0,12).map((key,i)=>{
            const box=text('label',window.scada.label(key));
            const chosen=window.scada.prefs().styles?.[key]||{};
            const color=document.createElement('input');
            color.type='color';color.value=chosen.color||palette[i%palette.length];
            const stroke=document.createElement('select');
            ['solid','dashed','dotted'].forEach(type=>stroke.append(window.scada.option(type,type)));
            stroke.value=chosen.type||'solid';
            const update=()=>window.scada.save({styles:{...window.scada.prefs().styles,[key]:{color:color.value,type:stroke.value}}}).then(refresh);
            color.onchange=stroke.onchange=update;
            box.append(color,stroke);
            return box;
        }));
        $('applyTemplate').onclick=()=>window.scada.useSeries(templates[val('trendTemplate')]||[]);
    }
    async function exportCsv(){
        const response=await fetch('/api/trend.csv',{method:'POST',headers:{'X-OpenHVAC-Token':token,'Content-Type':'application/json'},body:JSON.stringify(query())});
        if(!response.ok)throw Error((await response.json()).error);
        window.scada.saveFile(await response.blob(),'openhvac-trend.csv');
    }
    function image(format){
        if(!graph)return;
        const svg=$('trendChart').querySelector('svg');
        if(!svg)return;
        const markup=new XMLSerializer().serializeToString(svg);
        if(format==='svg'){window.scada.saveFile(new Blob([markup],{type:'image/svg+xml'}),'openhvac-trend.svg');return;}
        const drawing=new Image();
        drawing.onload=()=>{
            const canvas=document.createElement('canvas');
            canvas.width=drawing.width*2;canvas.height=drawing.height*2;
            canvas.getContext('2d').drawImage(drawing,0,0,canvas.width,canvas.height);
            canvas.toBlob(blob=>window.scada.saveFile(blob,'openhvac-trend.png'));
        };
        drawing.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(markup);
    }
    $('trendUpdate').onclick=refresh;
    for(const id of ['trendSession','trendCompare','trendFrom','trendTo'])$(id).onchange=refresh;
    $('trendFocus').onclick=()=>{const focused=$('trendPrint').classList.toggle('trend-max');$('trendFocus').textContent=focused?'Palauta':'Suurenna kuvaaja';graph?.resize();};
    $('trendPng').onclick=()=>image('png');
    $('trendSvg').onclick=()=>image('svg');
    $('trendCsv').onclick=()=>exportCsv().catch(error=>$('trendStatus').textContent=error.message);
    $('trendPdf').onclick=()=>window.scada.print();
    $('saveTrendTemplate').onclick=()=>{
        const name=val('trendTemplateName').trim();
        if(!name){$('trendStatus').textContent='Anna kuvaajapohjalle nimi.';return;}
        window.scada.save({templates:{...window.scada.prefs().templates,[name]:window.scada.selection()}}).then(sync);
    };
    return {sync,refresh,query,latest:()=>latest};
})();
