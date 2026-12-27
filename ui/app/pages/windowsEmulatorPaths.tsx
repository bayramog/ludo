import { useEffect, useState } from "react";
import { FileSelectionType, openFilePicker } from "@ludo/host";
import { FaCheck, FaFolderOpen, FaGamepad, FaSync } from "react-icons/fa";
import { WindowsEmulator, loadEmulatorStatus } from "../emulator";
import { t } from "../i18n";
import { UserMenuRow } from "../kit";
import { EmulatorBuild, listEmulatorBuilds, scanWindowsEmulators, setWindowsEmulatorPaths } from "../rpc";
import { toaster } from "../toast";

export type WindowsPathProps = {
  emu: WindowsEmulator; builds?: EmulatorBuild[];
  onSaved: () => void; closeModal?: () => void;
};

export function WindowsBuildChoices({ emuKey, current, builds = [], onPick }: {
  emuKey: string; current: string; builds?: EmulatorBuild[]; onPick: (path: string) => void;
}) {
  const [matches, setMatches] = useState<EmulatorBuild[]>([]);
  const [notice, setNotice] = useState('');
  const [scanning, setScanning] = useState(false);
  const scan = async () => {
    if (scanning) return;
    setScanning(true);
    try {
      const picked = await openFilePicker(FileSelectionType.FOLDER, '', false, true);
      if (!picked?.realpath) return;
      setMatches([]);
      setNotice('');
      const result = await scanWindowsEmulators(emuKey, picked.realpath);
      if (!result?.success) {
        setNotice(t('emulators.scanFailed'));
        return;
      }
      setMatches(result.builds);
      if (result.truncated || result.skipped) setNotice(t('emulators.scanPartial'));
      else if (!result.builds.length) setNotice(t('emulators.noneFound'));
    } catch { setNotice(t('emulators.scanFailed')); }
    finally { setScanning(false); }
  };
  const choices = new Map<string, EmulatorBuild>();
  for (const item of [...matches, ...builds]) {
    choices.set(item.path.toLowerCase(), item);
  }
  return (
    <>
      <UserMenuRow icon={<FaFolderOpen size={14} />} label={t('emulators.scanFolder')}
        onSelect={() => void scan()} />
      {(scanning || notice) && <div role="status">{scanning ? t('emulators.scanningFolder') : notice}</div>}
      {Array.from(choices.values()).map((b) => (
        <UserMenuRow key={b.path}
          icon={current.toLowerCase() === b.path.toLowerCase() ? <FaCheck size={14} /> : <FaGamepad size={14} />}
          label={b.label} onSelect={() => onPick(b.path)} />
      ))}
    </>
  );
}

// Eden picks its own data root based on the selected executable. Other
// builds can keep an independently selected data folder.
export function WindowsEmulatorPaths({ emu, builds, onSaved, closeModal }: WindowsPathProps) {
  // Save readers with no launch entry don't have a preloaded build list.
  const [extra, setExtra] = useState<EmulatorBuild[]>([]);
  const cemu = emu.key === 'cemu';
  const ps2 = emu.key === 'pcsx2' || emu.key === 'armsx2';
  const folderLabel = cemu ? t('emulators.cemuMlc') : t('emulators.dataFolder');
  const data = emu.key === 'eden' ? '' : emu.custom_data_directory;
  const folder = cemu ? emu.mlc_directory || data : emu.data_directory;
  useEffect(() => {
    if (builds) return;
    let active = true;
    listEmulatorBuilds(emu.key).then((r) => {
      if (active && r?.success) setExtra(r.builds || []);
    }).catch(() => { /* manual selection still works */ });
    return () => { active = false; };
  }, [emu.key, builds]);

  const onSave = async (exe: string, data: string) => {
    try {
      const result = await setWindowsEmulatorPaths(emu.key, exe, data);
      if (!result?.success) {
        if (result?.status === 'running') {
          toaster.toast(ps2
            ? { title: emu.name, body: t('emulators.ps2Running') }
            : cemu
            ? { title: emu.name, body: t('emulators.cemuRunning') }
            : { title: t('emulators.switchRunning'), body: t('emulators.switchRunningBody') });
        } else if (ps2 && result?.status === 'gamecfg') {
          toaster.toast({ title: emu.name, body: t('emulators.ps2Gamecfg') });
        } else if (cemu && result?.status === 'cemu-mlc') {
          toaster.toast({ title: emu.name, body: t('emulators.cemuMlcError') });
        } else {
          toaster.toast({ title: emu.name, body: result?.status === 'eden-root'
            ? t('emulators.edenData') : result?.message || t('folders.couldNotUpdate') });
        }
        return;
      }
      await loadEmulatorStatus(true);
      onSaved();
    } catch { toaster.toast({ title: emu.name, body: t('folders.couldNotUpdate') }); }
  };
  const choose = async (file: boolean) => {
    closeModal?.();
    try {
      const picked = await openFilePicker(
        file ? FileSelectionType.FILE : FileSelectionType.FOLDER,
        (file ? emu.executable : folder) || '', file, !file);
      if (picked?.realpath) onSave(
        file ? picked.realpath : emu.custom_path,
        file ? data : picked.realpath);
    } catch { /* dismissed */ }
  };
  const save = (exe: string, data: string) => { closeModal?.(); onSave(exe, data); };
  return (
    <>
      {ps2 && (emu.path_error || emu.gamecfg === false) && (
        <div role="alert">{emu.path_error ? t('emulators.ps2Paths') : t('emulators.ps2Gamecfg')}</div>
      )}
      <UserMenuRow icon={<FaGamepad size={14} />} label={t('emulators.chooseExe')}
        onSelect={() => void choose(true)} />
      <WindowsBuildChoices emuKey={emu.key} current={emu.executable} builds={builds || extra}
        onPick={(path) => save(path, data)} />
      {emu.custom_path && (
        <UserMenuRow icon={<FaSync size={14} />} label={`${t('folders.emulatorPath')} · ${t('emulators.automatic')}`}
          onSelect={() => save('', data)} />
      )}
      {emu.key === 'eden' ? <div>{t('emulators.edenData')}</div> : (
        <UserMenuRow icon={<FaFolderOpen size={14} />} label={folderLabel}
          onSelect={() => void choose(false)} />
      )}
      {(emu.custom_data_directory || emu.legacy_data_directory) && (
        <UserMenuRow icon={<FaSync size={14} />} label={`${folderLabel} · ${t('emulators.automatic')}`}
          onSelect={() => save(emu.custom_path, '')} />
      )}
    </>
  );
}
