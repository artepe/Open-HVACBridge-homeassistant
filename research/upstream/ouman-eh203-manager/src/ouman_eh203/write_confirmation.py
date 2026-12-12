"""Shared desktop confirmation for a validated draft; no transport access."""
from PySide6.QtWidgets import QMessageBox,QInputDialog
from .bench_parameter import draft_write_policy
from .connection_policy import PRODUCTION, TEST_DEVICE, draft_allowed
from .experimental_parameters import warnings_for


def confirm_write(parent,approved,lines,lang,*,mode=None):
    fi=lang=='fi'
    def t(a,b):
        return a if fi else b
    if mode is not None and not draft_allowed(mode, approved):
        return None
    policy=draft_write_policy(approved)
    keys={key for key,_,_ in approved.changes}
    notice=[t('Muutokset vaikuttavat kohdelaitteen lämmönsäätöön.','Changes affect the target controller’s heating regulation.')]
    if 'dhw_setpoint' in keys:
        notice.append(t('Varmista käyttöveden turvallinen lämpötila ja palovammojen ehkäisy.',
                        'Ensure safe domestic hot water temperature and scald prevention.'))
    if any(k.endswith(('_p_band','_i_time','_d_time','_feedforward','_fast_drive')) for k in keys):
        notice.append(t('Viritysarvot vaikuttavat säädön vakauteen.',
                        'Tuning values affect control stability.'))
    if any('alarm' in k for k in keys):
        notice.append(t('Hälytysasetukset vaikuttavat poikkeamien havaitsemiseen.',
                        'Alarm settings affect detection of abnormal conditions.'))
    if any(k.startswith(('r1_','r2_','pump_')) or 'summer_valve' in k for k in keys):
        notice.append(t('Rele- ja pumppuasetukset voivat muuttaa lähtöjen toimintaa.',
                        'Relay and pump settings can change output operation.'))
    notice.append(t('Ennen kirjoitusta otetaan turvavarmuuskopio. Lopputulos tarkistetaan takaisinluvulla.',
                    'A safety backup is captured before writing. The result is checked by readback.'))
    prompt='\n'.join(lines)+'\n\n'+'\n'.join(notice)
    title=t('Vahvista muutokset','Confirm changes')
    if mode==PRODUCTION or (policy=='routine' and mode!=TEST_DEVICE):
        if approved.experimental_settings:
            warnings=warnings_for(approved.changes,fi=fi)
            if warnings:
                prompt+='\n\n'+'\n'.join(warnings)
            prompt+='\n\n'+t('Tunnistettu asetus ei tarkoita, että kaikki arvot on laitetestattu. Tarkista LCD ja asennuksen vaatimukset.',
                               'Mapped settings are not all physically write-tested. Check the LCD and installation requirements.')
        msg=QMessageBox(parent)
        msg.setWindowTitle(title)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setText(prompt)
        msg.setInformativeText(t(
            'Varmista, että arvot sopivat asennuksen lämpötila- ja turvallisuusrajoihin. Kirjoitukset on testattu eristetyllä laitteella, ei kuormitetun järjestelmän toiminnallisessa hyväksyntätestissä. Tarkista toiminta muutoksen jälkeen.',
            'Ensure values suit installation temperature and safety limits. Writes were tested on an isolated controller, not functionally accepted under connected loads. Check operation after the change.'))
        write=msg.addButton(t('Kirjoita muutokset','Write changes'),QMessageBox.ButtonRole.AcceptRole)
        cancel=msg.addButton(t('Peruuta','Cancel'),QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(cancel)
        msg.setEscapeButton(cancel)
        msg.exec()
        return 'APPLY' if msg.clickedButton() is write else None
    required='BENCH EXPERIMENTAL' if policy in ('experimental_firmware','experimental_settings') else 'BENCH'
    if approved.experimental_firmware:
        prompt+='\n\n'+t('VAROITUS: firmwarea ei ole kirjoitustestattu. Sama lohkorakenne ei todista asetusten merkitystä.',
                           'WARNING: firmware write behavior is untested. Matching layout does not establish field semantics.')
    if policy=='experimental_settings':
        prompt+='\n\n'+t('VAROITUS: asetusmuutos on kokeellinen. Takaisinluku ei takaa toiminnallista oikeellisuutta.',
                           'WARNING: experimental setting change. Readback does not establish correct operation.')
        warnings=warnings_for(approved.changes,fi=fi)
        if warnings:
            prompt+='\n'+'\n'.join(warnings)
    if approved.curves and policy!='routine':
        prompt+='\n\n'+t('Kokeellinen käyräkirjoitus: tarkista käyrä LCD:ltä ja mahdolliset automaattiset muutokset. Takaisinluku ei osoita toiminnallista oikeellisuutta.',
                           'Experimental curve write: check the curve on the LCD and any automatic changes. Readback does not establish correct operation.')
    if getattr(approved, 'partial_layout', ()) and (approved.experimental_firmware or approved.experimental_settings):
        prompt+='\n\n'+t('Tarkista nykyinen asetusarvo säätimen LCD-näytöltä ennen vahvistamista. Kentän merkitystä tässä rakenteessa ei ole varmennettu.',
                           'Compare the current setting with the controller LCD before confirming. Field semantics in this layout are unverified.')
    prompt+='\n\n'+t('Vain eristetty kohdelaite, kuormat irrotettu. Vahvista kirjoittamalla ',
                        'Isolated target controller only, loads disconnected. Type to confirm: ')+required
    value,ok=QInputDialog.getText(parent,title,prompt)
    return value if ok and value==required else None
