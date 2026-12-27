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

// Eden picks its own data root based on the selected executable. Other
// builds can keep an independently selected data folder.
export function WindowsEmulatorPaths({ emu, builds, onSaved, closeModal }: WindowsPathProps) {
  // Save readers with no launch entry don't have a preloaded build list.
  const [extra, setExtra] = useState<EmulatorBuild[]>([]);
  const [matches, setMatches] = useState<EmulatorBuild[]>([]);
  const [notice, setNotice] = useState('');
  const [scanning, setScanning] = useState(false);
  const data = emu.key === 'eden' ? '' : emu.custom_data_directory;
  useEffect(() => {
    if (builds) return;
    let active = true;
    listEmulatorBuilds(emu.key).then((r) => {
      if (active && r?.success) setExtra(r.builds || []);
    }).catch(() => { /* manual selection still works */ });
    return () => { active = false; };
  }, [emu.key, builds]);

  const scan = async () => {
    if (scanning) return;
    setScanning(true);
    try {
      const picked = await openFilePicker(FileSelectionType.FOLDER, '', false, true);
      if (!picked?.realpath) return;
      setMatches([]);
      setNotice('');
      const result = await scanWindowsEmulators(emu.key, picked.realpath);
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
  for (const item of [...matches, ...(builds || extra)]) {
    choices.set(item.path.toLowerCase(), item);
  }
  const onSave = async (exe: string, data: string) => {
    try {
      const result = await setWindowsEmulatorPaths(emu.key, exe, data);
      if (!result?.success) {
        if (result?.status === 'running') {
          toaster.toast({ title: t('emulators.switchRunning'), body: t('emulators.switchRunningBody') });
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
        (file ? emu.executable : emu.data_directory) || '', file, !file);
      if (picked?.realpath) onSave(
        file ? picked.realpath : emu.custom_path,
        file ? data : picked.realpath);
    } catch { /* dismissed */ }
  };
  const save = (exe: string, data: string) => { closeModal?.(); onSave(exe, data); };
  return (
    <>
      <UserMenuRow icon={<FaGamepad size={14} />} label={t('emulators.chooseExe')}
        onSelect={() => void choose(true)} />
      <UserMenuRow icon={<FaFolderOpen size={14} />} label={t('emulators.scanFolder')}
        onSelect={() => void scan()} />
      {(scanning || notice) && <div role="status">{scanning ? t('emulators.scanningFolder') : notice}</div>}
      {emu.custom_path && (
        <UserMenuRow icon={<FaSync size={14} />} label={`${t('folders.emulatorPath')} · ${t('emulators.automatic')}`}
          onSelect={() => save('', data)} />
      )}
      {Array.from(choices.values()).map((b) => (
        <UserMenuRow key={b.path}
          icon={emu.executable === b.path ? <FaCheck size={14} /> : <FaGamepad size={14} />}
          label={b.label} onSelect={() => save(b.path, data)} />
      ))}
      {emu.key === 'eden' ? <div>{t('emulators.edenData')}</div> : (
        <UserMenuRow icon={<FaFolderOpen size={14} />} label={t('emulators.dataFolder')}
          onSelect={() => void choose(false)} />
      )}
      {emu.custom_data_directory && (
        <UserMenuRow icon={<FaSync size={14} />} label={`${t('emulators.dataFolder')} · ${t('emulators.automatic')}`}
          onSelect={() => save(emu.custom_path, '')} />
      )}
    </>
  );
}
