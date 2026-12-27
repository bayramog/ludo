import { Focusable } from "@ludo/host";
import { FaChevronLeft, FaChevronRight, FaCog, FaGamepad, FaGlobeEurope, FaLanguage, FaPuzzlePiece } from "react-icons/fa";
import { v2Page } from "../focus";
import { t, tLanguage } from "../i18n";
import { GameActionButton, V2CardRow, V2SettingsSection } from "../kit";
import { libBack, libNavigate } from "../nav";
import { useAutoFocus } from "../shell";
import { V2 } from "../theme";
import { ALL, Outcome, Shown, languageChoice, openEmulatorSettings, pickGlobalLanguage, pickLanguage, pickRegion, region, shownEmulator, spinner, summary, useEmulatorSettings } from "../emulatorSettings";
// Settings ▸ Emulators ▸ Emulator settings: what is set for all of them, then
// each emulator and core with a page of its own, which its gear on the
// Emulators and Cores pages opens too. A setting an emulator doesn't have isn't
// shown there. One more setting is one more row on
// the global page, on the emulator's page, or on both.

const HUB = '/romm-sync-emulator-settings';

// Set on the way to an emulator's page: its row says what it is set to, so
// coming back it may read otherwise and has to be told apart by this.
let _leftFor = '';

function Page({ title, back, children }: { title: string; back: () => void; children: any }) {
  return v2Page(
    <Focusable noFocusRing onCancelButton={back} onCancelActionDescription={t('common.back')}
      style={{ maxWidth: '760px', margin: '0 auto', padding: '20px 20px 0' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
        <GameActionButton name={t('common.back')} icon={<FaChevronLeft size={16} />} onClick={back} />
        <div style={{ fontSize: '24px', fontWeight: 800, letterSpacing: '-0.01em' }}>{title}</div>
      </div>
      {children}
    </Focusable>
  );
}

const Card = ({ children }: { children: any }) => (
  <div style={{
    display: 'flex', flexDirection: 'column', borderRadius: V2.radiusCard, background: V2.surface,
    border: `1px solid ${V2.border}`, overflow: 'hidden',
  }}>{children}</div>
);

const chevron = <FaChevronRight size={12} style={{ color: V2.fgFaint }} />;

/** The value at a row's end: its flag, its name, and that the row opens. */
const Value = ({ shown }: { shown: Shown }) => (
  <span style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px', color: V2.fgMuted }}>
    {shown.flag}{shown.label}{chevron}
  </span>
);

/** Until the settings are there, or instead of them. */
const Waiting = ({ unread }: { unread: boolean }) => (
  <div role="status" style={{ fontSize: '13px', color: V2.fgMuted, padding: '0 2px' }}>
    {unread ? t('emuSettings.unread') : spinner}
  </div>
);

export function EmulatorSettingsPage() {
  const { info, unread } = useEmulatorSettings();
  // Only those that run the user's games, as on the Cores page.
  const emulators = (info?.emulators || []).filter((e) => e.used);
  const others = info?.others || [];
  const rows = [
    ...emulators.map((e) => ({ key: e.key, name: e.name, says: summary(e), settable: true })),
    ...others.map((e) => ({ key: e.key, name: e.name, says: t('emuSettings.none'), settable: false })),
  ];
  const leftFor = _leftFor;
  const left = useAutoFocus(!!info && !!leftFor);
  return (
    <Page title={t('emuSettings.heading')} back={() => { _leftFor = ''; libBack('/romm-sync-emulators'); }}>
      <div style={{ marginBottom: '32px' }}>
        <Card>
          <V2CardRow first last icon={<FaCog size={15} />} title={t('emuSettings.global')}
            subtitle={t('emuSettings.globalHint')} right={chevron}
            focusRef={leftFor === ALL ? left : undefined}
            onClick={() => { _leftFor = ALL; libNavigate('/romm-sync-emulator-settings-global'); }} />
        </Card>
      </div>
      {!info && <Waiting unread={unread} />}
      {info && (
        <V2SettingsSection title={t('emuSettings.perEmulator')}>
          {rows.length === 0 && <div style={{ fontSize: '13px', color: V2.fgMuted, padding: '0 2px' }}>{t('emuSettings.noneUsed')}</div>}
          {rows.length > 0 && <Card>
            {rows.map((row, i) => {
              const core = row.key.startsWith('core_');
              return (
                <V2CardRow key={row.key} divider={i > 0} first={i === 0} last={i === rows.length - 1}
                  icon={core ? <FaPuzzlePiece size={14} /> : <FaGamepad size={15} />}
                  title={row.name} disabled={!row.settable} focusRef={row.key === leftFor ? left : undefined}
                  subtitle={[core && t('emuSettings.core'), row.says].filter(Boolean).join(' · ')}
                  right={row.settable ? chevron : undefined}
                  onClick={() => { _leftFor = row.key; openEmulatorSettings(row.key); }} />
              );
            })}
          </Card>}
        </V2SettingsSection>
      )}
    </Page>
  );
}

export function GlobalEmulatorSettingsPage() {
  const state = useEmulatorSettings();
  const { info, unread } = state;
  const busy = state.busy?.emulator === ALL;
  const first = useAutoFocus(!!info);
  return (
    <Page title={t('emuSettings.global')} back={() => libBack(HUB)}>
      {!info && <Waiting unread={unread} />}
      {info && (
        <>
          <Card>
            <V2CardRow first last focusRef={first} icon={busy ? spinner : <FaLanguage size={17} />}
              title={t('emuSettings.language')}
              subtitle={busy ? t('emuSettings.applying') : t('emuSettings.globalSays')}
              right={<Value shown={languageChoice(info, info.choice)} />}
              onClick={() => pickGlobalLanguage(info)} />
          </Card>
          <Outcome emulator={ALL} state={state} />
        </>
      )}
    </Page>
  );
}

export function OneEmulatorSettingsPage() {
  const state = useEmulatorSettings();
  const { info, unread } = state;
  const e = info?.emulators.find((one) => one.key === shownEmulator());
  const first = useAutoFocus(!!e);
  const back = () => libBack(HUB);
  if (!e || !info) {
    return <Page title={t('emuSettings.heading')} back={back}>
      {info || !shownEmulator()
        ? <div style={{ fontSize: '14px', color: V2.fgMuted }}>{t('emuSettings.noneSelected')}</div>
        : <Waiting unread={unread} />}
    </Page>;
  }
  const busy = state.busy?.emulator === e.key ? state.busy.option : null;
  // Said when it isn't what was asked for: left alone, open, lacking it…
  const now = (value: string) => ` · ${t('emuSettings.now', { value })}`;
  const choice = e.choice || info.choice;
  const wanted = choice === 'system' ? info.system : choice;
  const wantedRegion = e.region_choice || e.region_auto;
  return (
    <Page title={e.name} back={back}>
      <Card>
        <V2CardRow first last={!e.regions.length} focusRef={first} icon={busy === 'language' ? spinner : <FaLanguage size={17} />}
          title={t('emuSettings.language')}
          subtitle={busy === 'language' ? t('emuSettings.applying')
            : t(e.choice ? 'emuSettings.own' : 'emuSettings.followsGlobal')
              + (e.language && e.language !== wanted ? now(tLanguage(e.language)) : '')}
          right={<Value shown={languageChoice(info, choice)} />}
          onClick={() => pickLanguage(info, e)} />
        {e.regions.length > 0 && <V2CardRow divider last icon={busy === 'region' ? spinner : <FaGlobeEurope size={15} />}
          title={t('emuSettings.region')}
          subtitle={busy === 'region' ? t('emuSettings.applying')
            : t(e.region_choice ? 'emuSettings.own' : 'emuSettings.byLanguage')
              + (e.region && e.region !== wantedRegion ? now(region(e.region).label) : '')}
          right={<Value shown={region(wantedRegion)} />}
          onClick={() => pickRegion(e)} />}
      </Card>
      <Outcome emulator={e.key} state={state} />
    </Page>
  );
}
