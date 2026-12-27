import { cloneElement, useEffect, useState } from "react";
import { FaCheck, FaCog, FaExclamationTriangle, FaGlobe, FaInfoCircle, FaSync } from "react-icons/fa";
import { Focusable, showModal } from "@ludo/host";
import { t, tLanguage } from "./i18n";
import { AllEmulatorSettings, EmulatorSettingResult, EmulatorSettings, getEmulatorLanguages, setEmulatorLanguage, setEmulatorRegion } from "./rpc";
import { GameActionButton, PickerModal } from "./kit";
import { libNavigate } from "./nav";
import { EMOJI_FONT, languageFlag } from "./tiles";
import { V2 } from "./theme";
import { toaster } from "./toast";
// What Ludo sets in the emulators' own settings: their language, for all of
// them or for one, and their console's region. Shared by the settings pages
// (pages/emulatorSettings.tsx) and the gear on each emulator and core.
//
// The backend writes it into the emulators' settings and checks it again when
// a game starts; this only asks for it and says what came of it.

/** The choice of all emulators, where one's key is expected. */
export const ALL = 'default';

type Option = 'language' | 'region';
type Shared = {
  info: AllEmulatorSettings | null;
  /** They couldn't be read. */
  unread: boolean;
  /** What is being changed: whose (ALL for all of them), and which setting. */
  busy: { emulator: string; option: Option } | null;
  /** What came of the last change, and of whose. */
  last: { emulator: string; results: EmulatorSettingResult[]; error: boolean } | null;
};
let _shared: Shared = { info: null, unread: false, busy: null, last: null };
const _subs = new Set<(s: Shared) => void>();
function update(change: Partial<Shared>) {
  _shared = { ..._shared, ...change };
  _subs.forEach((fn) => fn(_shared));
}

// Counts the changes: an answer asked for before one is out of date.
let _changes = 0;
async function load() {
  const asked = _changes;
  try {
    const r = await getEmulatorLanguages();
    if (asked !== _changes) return;
    update(r?.success ? { info: r, unread: false } : { unread: true });
  } catch { update({ unread: true }); }
}
/** Another build of an emulator can keep its settings elsewhere. */
export const reloadEmulatorSettings = load;

/** The settings, read again whenever `installed` changes (an emulator or a
 *  core came or went), and not before the page knows it (null). */
export function useEmulatorSettings(installed: string | null = ''): Shared {
  const [state, setState] = useState(_shared);
  useEffect(() => {
    _subs.add(setState);
    setState(_shared);
    // What came of a change is news once, not each time a page is opened.
    return () => { _subs.delete(setState); if (!_shared.busy) update({ last: null }); };
  }, []);
  useEffect(() => { if (installed !== null) load(); }, [installed]);
  return state;
}

// ── Which emulator's page is open ───────────────────────────────────────────
// Kept here as the game and grid pages keep theirs: a view takes no parameter.
let _shown = '';
export const shownEmulator = () => _shown;
export function openEmulatorSettings(key: string) {
  _shown = key;
  libNavigate('/romm-sync-emulator-settings-one');
}

// ── Changing one ────────────────────────────────────────────────────────────

// The statuses in the order they are read out, and how each is said.
const LINES: { status: EmulatorSettingResult['status']; key: string; tone: 'good' | 'info' | 'bad' }[] = [
  { status: 'changed', key: 'emuSettings.changed', tone: 'good' },
  { status: 'restored', key: 'emuSettings.restored', tone: 'good' },
  { status: 'already', key: 'emuSettings.already', tone: 'good' },
  { status: 'failed', key: 'emuSettings.failed', tone: 'bad' },
  { status: 'running', key: 'emuSettings.running', tone: 'bad' },
  { status: 'no-config', key: 'emuSettings.noConfig', tone: 'info' },
  { status: 'unsupported', key: 'emuSettings.unsupported', tone: 'info' },
];
const linesOf = (results: EmulatorSettingResult[]) => LINES.map((l) => ({
  ...l, names: results.filter((r) => r.status === l.status).map((r) => r.name).join(', '),
})).filter((l) => l.names);

async function choose(option: Option, emulator: string, choice: string) {
  if (_shared.busy) return;
  _changes++;
  update({ busy: { emulator, option }, last: null });
  let results: EmulatorSettingResult[] | null = null;
  try {
    const r = await (option === 'region' ? setEmulatorRegion : setEmulatorLanguage)(emulator, choice);
    if (r?.success) {
      results = r.results || [];
      update({ info: r });
    }
  } catch { /* said below */ }
  _changes++;
  update({ busy: null, last: { emulator, results: results || [], error: !results } });
  if (!results) {
    toaster.toast({ title: t('emuSettings.notDone'), body: t('emuSettings.noAnswer') });
    return;
  }
  const lines = linesOf(results);
  const changed = results.some((r) => r.status === 'changed' || r.status === 'restored');
  const bad = lines.some((l) => l.tone === 'bad');
  // The page lists them all; the toast has room for what matters most.
  const main = lines.find((l) => l.tone === 'bad') || lines[0];
  toaster.toast({
    title: t(bad ? (changed ? 'emuSettings.notAllDone' : 'emuSettings.notDone')
      : changed ? 'emuSettings.done'
        : results.length && results.every((r) => r.status === 'already') ? 'emuSettings.alreadyDone'
          : 'emuSettings.saved'),
    body: main ? t(main.key, { names: main.names }) : '',
  });
}

// ── What a value looks like ─────────────────────────────────────────────────

export type Shown = { flag: any; label: string };

const emoji = (glyph: string) => glyph
  ? <span style={{ fontFamily: EMOJI_FONT, fontSize: '16px', lineHeight: 1 }}>{glyph}</span>
  : <FaGlobe size={14} />;
const none = (): Shown => ({ flag: null, label: t('emuSettings.off') });

// Alone on its row: French writes its languages in lower case.
const languageName = (code: string) => {
  const name = tLanguage(code);
  return name.charAt(0).toUpperCase() + name.slice(1);
};
const language = (code: string): Shown => ({ flag: emoji(languageFlag(code)), label: languageName(code) });
/** 'off', 'system' or a language code. */
export const languageChoice = (info: AllEmulatorSettings, choice: string): Shown =>
  choice === 'off' ? none()
    : choice !== 'system' ? language(choice)
      : !info.system ? { flag: emoji(''), label: t('emuSettings.system') }
        : { flag: emoji(languageFlag(info.system)), label: t('emuSettings.systemIs', { language: tLanguage(info.system) }) };

/** A region's code, or '' for one left alone. */
export const region = (code: string): Shown => code ? {
  flag: emoji(String.fromCodePoint(...[...code.toUpperCase()].map((c) => 0x1F1E6 + c.charCodeAt(0) - 65))),
  label: t(`emuSettings.region.${code}`),
} : none();

/** What an emulator is set to now, in a line. */
export const summary = (e: EmulatorSettings) =>
  [e.language && languageName(e.language), e.region && region(e.region).label].filter(Boolean).join(' · ');

// ── The choices ─────────────────────────────────────────────────────────────

type Choice = { value: string; shown: Shown };
function pick(title: string, message: string, current: string, choices: Choice[], onPick: (value: string) => void) {
  if (_shared.busy) return;
  showModal(
    <PickerModal title={title} message={message} items={choices.map(({ value, shown }) => ({
      key: value || 'follow', label: shown.label, icon: shown.flag, active: value === current,
      trailing: value === current ? <FaCheck size={13} style={{ color: V2.brand }} /> : undefined,
      onSelect: () => onPick(value),
    }))} />
  );
}

const languages = (info: AllEmulatorSettings, codes: string[]): Choice[] =>
  ['off', 'system', ...codes].map((value) => ({ value, shown: languageChoice(info, value) }));

export function pickGlobalLanguage(info: AllEmulatorSettings) {
  pick(t('emuSettings.language'), t('emuSettings.languageExplains'), info.choice,
    languages(info, info.languages), (value) => choose('language', ALL, value));
}

export function pickLanguage(info: AllEmulatorSettings, e: EmulatorSettings) {
  const all = languageChoice(info, info.choice);
  pick(t('emuSettings.languageOf', { name: e.name }), t('emuSettings.languageExplains'), e.choice, [
    { value: '', shown: { flag: all.flag, label: t('emuSettings.follow', { choice: all.label }) } },
    ...languages(info, e.languages),
  ], (value) => choose('language', e.key, value));
}

export function pickRegion(e: EmulatorSettings) {
  const auto = region(e.region_auto);
  pick(t('emuSettings.regionOf', { name: e.name }), t('emuSettings.regionExplains'), e.region_choice, [
    { value: '', shown: { flag: auto.flag, label: t('emuSettings.byLanguageIs', { region: auto.label }) } },
    ...e.regions.map((value) => ({ value, shown: region(value) })),
  ], (value) => choose('region', e.key, value));
}

// ── Shared pieces ───────────────────────────────────────────────────────────

export const spinner = <FaSync size={14} style={{ animation: 'spin 1s linear infinite' }} />;

/** What came of the last change of `emulator`, said on its page:
 *  notifications can be off. Always there, as a screen reader only reads out
 *  what changes in it. */
export function Outcome({ emulator, state }: { emulator: string; state: Shared }) {
  const last = !state.busy && state.last?.emulator === emulator ? state.last : null;
  const lines = last ? linesOf(last.results) : [];
  return (
    <div role="status" style={last ? {
      display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '12px', lineHeight: 1.4, padding: '12px 14px 0',
    } : undefined}>
      {last && !last.error && !lines.length && <Line tone="good">{t('emuSettings.saved')}</Line>}
      {last?.error && <Line tone="bad">{t('emuSettings.noAnswer')}</Line>}
      {lines.map((l) => <Line key={l.status} tone={l.tone}>{t(l.key, { names: l.names })}</Line>)}
    </div>
  );
}

function Line({ tone, children }: { tone: 'good' | 'info' | 'bad'; children: any }) {
  const Icon = tone === 'good' ? FaCheck : tone === 'bad' ? FaExclamationTriangle : FaInfoCircle;
  return (
    <div style={{ display: 'flex', gap: '10px', color: tone === 'bad' ? V2.danger : V2.fgMuted }}>
      <Icon size={12} style={{ flexShrink: 0, marginTop: '3px', color: tone === 'good' ? V2.brandHover : undefined }} />
      <div style={{ minWidth: 0 }}>{children}</div>
    </div>
  );
}

/** A card's row with, at its right, the gear that opens the settings of
 *  `emulator`, when it has any. Passes on what the card tells its rows
 *  (divider, first, last). The row stays mounted when the gear arrives, or the
 *  pad would lose its place. */
export function WithGear({ emulator, info, children, ...row }: {
  emulator?: string; info: AllEmulatorSettings | null; children: any; divider?: boolean; first?: boolean; last?: boolean;
}) {
  const mine = emulator ? info?.emulators.find((e) => e.key === emulator) : undefined;
  return (
    <Focusable noFocusRing flow-children="horizontal" style={{
      display: 'flex', alignItems: 'center', borderTop: row.divider ? `1px solid ${V2.border}` : 'none',
    }}>
      <div style={{ flex: '1 1 auto', minWidth: 0 }}>{cloneElement(children, { ...row, divider: false })}</div>
      {mine && (
        <div style={{ flexShrink: 0, padding: '0 12px 0 8px' }}>
          <GameActionButton height={38} name={t('emuSettings.ofName', { name: mine.name })} okHint={t('common.settings')}
            icon={<FaCog size={16} />} onClick={() => openEmulatorSettings(mine.key)} />
        </div>
      )}
    </Focusable>
  );
}
