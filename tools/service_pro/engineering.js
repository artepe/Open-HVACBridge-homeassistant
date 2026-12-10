'use strict';

const engineering = (() => {
    const versions = {thermia:['12','14','17.1','9.01','10'], nibe_tcp:['S1155','S1255','S1156','S1256']};
    let catalogData, snapshotPlan;
    let favorites = new Set();
    let proposed = new Map();
    const settings = () => ({profile:val('peProfile'), firmware:val('peFirmware')});
    const scope = key => Object.values(settings()).join('/') + '/' + key;
    const timeLabel = stamp => stamp ? new Date(stamp * 1000).toLocaleString('fi-FI') : '—';

    function option(value, label) {
        const node = text('option',label);
        node.value = value;
        return node;
    }

    async function run(fn) {
        await action(async () => {
            try { await fn(); }
            catch (error) {$('peStatus').textContent=error.message;}
        });
    }

    function resetPlan() {
        snapshotPlan=undefined;
        $('peConfirm').value='';
        $('pePlan').textContent='';
        $('peApply').disabled=true;
    }

    function showCompare() {
        const data = catalogData;
        if(!data) return;
        const baseline = data.backups.find(backup=>backup.id===val('peCompare'))?.rows || {};
        const filter = val('peFilter').toLowerCase().trim();
        const category = val('peCategory');
        const rows = [];
        for (const p of data.parameters) {
            if(category && p.category!==category) continue;
            const key = scope(p.key);
            const star = favorites.has(key);
            if($('peFavorites').checked && !star) continue;
            if(filter && ![p.name,p.address,p.description,p.manufacturer,p.category].join(' ').toLowerCase().includes(filter)) continue;
            const current = data.values[p.key];
            const previous = baseline[p.key];
            const next = proposed.get(key);
            const changed = (previous && current && previous.value!==current.value) ||
                (next !== undefined && String(current?.value)!==next);
            if($('peOnlyChanged').checked && !changed) continue;
            const row = document.createElement('tr');
            if(changed) row.classList.add('pe-changed');
            const favorite = text('button',star?'★':'☆');
            favorite.setAttribute('aria-label',(star?'Poista suosikeista ':'Lisää suosikkeihin ')+p.name);
            favorite.onclick = () => run(async()=>{
                const result=await api('/api/parameter-favorite',{key,favorite:!star});
                favorites=new Set(result.favorites);
                showCompare();
            });
            const name = text('strong',p.name);
            const description = text('small',p.description);
            const proposal = document.createElement('input');
            proposal.type='number'; proposal.step='any';
            proposal.value=next ?? '';
            proposal.setAttribute('aria-label','Ehdotus · '+p.name);
            proposal.onchange=()=>{
                if(proposal.value==='') proposed.delete(key); else proposed.set(key,proposal.value);
                if(p.write) $('peTarget').value=proposal.value;
                resetPlan();
                showCompare();
            };
            const source = text('a',p.verification);
            source.href=p.source;
            const identity = text('small',[p.manufacturer,p.model,p.firmware].join(' · '));
            const display = (value, unit) => typeof value==='string' && val('peProfile')==='ouman_native' ? value : fmt(value,unit);
            const shownValue = text('span',display(current?.value,current?.quality==='raw'?'raw':p.unit));
            const previousValue = previous ? text('small','Varmuuskopio '+display(previous.value,p.unit)) : null;
            const bounds = [current?.minimum??p.minimum,current?.maximum??p.maximum];
            const lastWrite = p.write ? data.changes.find(change=>change.parameter===p.key && change.verified) : null;
            const reading=[timeLabel(current?.time),...(lastWrite?[text('small','Kirjoituksen takaisinluku '+timeLabel(lastWrite.verified))]:[])];
            if(val('peProfile')==='thermia' && p.read && ['12','14','17.1'].includes(val('peFirmware'))){
                const read=text('button','Lue raw');
                read.onclick=()=>run(async()=>{
                    if(!confirm('Vahvista oikeus lukea valittu Thermia-rekisteri.')) return;
                    await api('/api/thermia-parameter',{...settings(),parameter:p.key,authorized:true});
                    await refresh();
                });
                reading.push(read);
            }
            const cells = [[favorite],[name,description],[p.address],[shownValue,previousValue].filter(Boolean),
                [val('peProfile')==='ouman_native'?'—':proposal],[p.datatype+(bounds[0]!=null?' · '+bounds.join('–'):'')],[p.read?(p.write?'Luku / sallittu kirjoitus':'Vain luku'):'Luettelo'],
                [source,identity],reading];
            for (const elements of cells) {
                const cell=document.createElement('td');
                cell.append(...elements);
                row.append(cell);
            }
            rows.push(row);
        }
        $('peRows').replaceChildren(...rows);
        const count=rows.length+' / '+data.parameters.length+' parametria';
        $('peStatus').textContent=data.blocked?'Kirjoitukset estetty · aiempi tulos epävarma · '+count:count;
    }

    async function refresh() {
        const selected = settings();
        const data = await api('/api/parameters',selected);
        if(JSON.stringify(selected)!==JSON.stringify(settings())) return;
        catalogData=data;
        favorites=new Set(data.favorites);
        const category=val('peCategory');
        const backup=val('peCompare');
        const categories=[...new Set(data.parameters.map(p=>p.category))];
        $('peCategory').replaceChildren(option('','Kaikki'),...categories.map(cat=>option(cat,cat)));
        if(categories.includes(category)) $('peCategory').value=category;
        const backups=data.backups.filter(b=>b.profile===selected.profile+'/'+selected.firmware);
        $('peCompare').replaceChildren(option('','Ei vertailua'),...backups.map(b=>option(b.id,b.label+' · '+timeLabel(b.time))));
        if(backups.some(b=>b.id===backup)) $('peCompare').value=backup;
        if(selected.profile==='nibe' && data.values['47007']) $('peExpected').value=data.values['47007'].value;
        $('peChanges').replaceChildren(...data.changes.map(change=>{
            const row=document.createElement('tr');
            const status=({verified:'Takaisinluettu',pending:'Kesken / epävarma',uncertain:'Epävarma'})[change.status];
            row.append(...[timeLabel(change.created),change.identity,change.parameter,
                change.original+' → '+change.target,status].map(value=>text('td',value)));
            const cell=document.createElement('td');
            if(change.verified && selected.profile==='nibe' && !data.blocked){
                const restore=text('button','Esikatsele palautus');
                restore.onclick=()=>run(()=>preview({restore:change.id}));
                cell.append(restore);
            }
            row.append(cell);
            return row;
        }));
        showCompare();
    }

    async function selectProfile() {
        resetPlan();
        const profile=val('peProfile'), options=versions[profile]??[];
        $('peFirmware').replaceChildren(...options.map(value=>option(value,value)));
        $('peFirmwareLabel').hidden=!options.length;
        $('peNibe').hidden=profile!=='nibe';
        $('peThermia').hidden=profile!=='thermia';
        $('peTuya').hidden=profile!=='mango';
        await refresh();
    }

    async function preview(request) {
        resetPlan();
        snapshotPlan=await api('/api/preview',request);
        const p=snapshotPlan.plan;
        $('pePlan').textContent=p.identity+' · '+p.parameter+' · '+p.original+' → '+p.target+' · voimassa 90 s';
    }

    $('engineeringDetails').ontoggle=()=>{if($('engineeringDetails').open)run(selectProfile)};
    $('peProfile').onchange=()=>run(selectProfile);
    $('peFirmware').onchange=()=>run(refresh);
    $('peRefresh').onclick=()=>run(refresh);
    for(const id of ['peCategory','peFavorites','peCompare','peOnlyChanged']) $(id).onchange=showCompare;
    $('peFilter').oninput=showCompare;
    $('peBackup').onclick=()=>run(async()=>{
        await api('/api/parameter-backup',{...settings(),label:val('peBackupName')});
        $('peBackupName').value='';
        await refresh();
    });
    $('tuyaRead').onclick=()=>run(async()=>{
        const group=[...new Set(catalogData.parameters.map(p=>p.category))].indexOf(val('peCategory'));
        if(group<0) throw Error('Valitse ensin yksi Tuya-kategoria');
        const credentials={host:val('tuyaHost'),device_id:val('tuyaId'),key:val('tuyaKey')};
        $('tuyaKey').value='';
        await api('/api/tuya-group',{...credentials,group,authorized:$('tuyaAuthorized').checked});
        await refresh();
    });
    $('peArm').onclick=()=>run(async()=>{
        resetPlan();
        $('peStatus').textContent=(await api('/api/parameter-arm',{authorization:val('peArmText')})).message;
        $('peArmText').value='';
    });
    $('pePreview').onclick=()=>run(()=>preview({parameter:'47007',expected:num('peExpected'),value:num('peTarget')}));
    for(const id of ['peExpected','peTarget']) $(id).oninput=resetPlan;
    $('peConfirm').oninput=()=>{$('peApply').disabled=!(snapshotPlan && val('peConfirm')==='APPLY')};
    $('peApply').onclick=()=>run(async()=>{
        const approved=snapshotPlan?.token;
        const confirm=val('peConfirm');
        resetPlan();
        const result=await api('/api/apply',{token:approved,confirm,authorized:true});
        await refresh();
        $('pePlan').textContent=result.message+' · '+result.actual;
    });
    $('peSimulate').onclick=()=>run(async()=>{
        const simulation=await api('/api/thermia-simulate',{point:num('simPoint'),expected:num('simExpected'),
            value:num('simTarget'),min:num('simMin'),max:num('simMax')});
        $('peSimResult').textContent='Simuloitu takaisinluku · '+simulation.readback.map(value=>fmt(value/100,'°C')).join(' / ');
    });
    return {resetPlan};
})();

window.resetParameterPlan=engineering.resetPlan;

async function showServiceHistory() {
    const result=await api('/api/service-history',{});
    const date=at=>new Date(at*1000).toLocaleString('fi-FI');
    $('serviceLog').replaceChildren(...result.records.map(record=>
        text('li',[date(record.time), record.customer,record.device,record.note].join(' · '))));
    $('serviceEvents').replaceChildren(...result.events.map(event=>
        text('li',[date(event.time),event.name,event.value,event.duration==null?'':fmt(event.duration,'s')].filter(value=>value!=='').join(' · '))));
}
$('serviceHistory').ontoggle=()=>{if($('serviceHistory').open)action(showServiceHistory)};
$('reloadService').onclick=()=>action(showServiceHistory);
$('saveService').onclick=()=>action(async()=>{
    await api('/api/service-history',{customer:val('serviceCustomer'),device:val('serviceDevice'),note:val('serviceNote')});
    await showServiceHistory();
    $('serviceStatus').textContent='Huoltomerkintä tallennettu paikallisesti';
});
$('exportJson').onclick=()=>action(()=>download('/api/session.json','openhvac-session.json'));
$('printService').onclick=()=>{
    if(window.webkit?.messageHandlers?.printService) window.webkit.messageHandlers.printService.postMessage(null);
    else window.print();
};
