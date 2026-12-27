import { useEffect, useState } from "react";
import { FileSelectionType, openFilePicker } from "@ludo/host";
import { FaCheck, FaFolderOpen, FaGamepad, FaSync } from "react-icons/fa";
import { WindowsEmulator, loadEmulatorStatus } from "../emulator";
import { t } from "../i18n";
import { UserMenuRow } from "../kit";
import { EmulatorBuild, listEmulatorBuilds, setWindowsEmulatorPaths } from "../rpc";
import { toaster } from "../toast";

export type WindowsPathProps = {
  emu: WindowsEmulator; builds?: EmulatorBuild[];
  onSaved: () => void; closeModal?: () => void;
};

// A portable build may have its own saves. Pin or reset either path
// without changing the other.
export function WindowsEmulatorPaths({ emu, builds, onSaved, closeModal }: WindowsPathProps) {
  // Save readers with no launch entry don't have a preloaded build list.
  const [extra, setExtra] = useState<EmulatorBuild[]>([]);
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
        toaster.toast({ title: emu.name, body: result?.message || t('folders.couldNotUpdate') });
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
        file ? emu.custom_data_directory : picked.realpath);
    } catch { /* dismissed */ }
  };
  const save = (exe: string, data: string) => { closeModal?.(); onSave(exe, data); };
  return (
    <>
      <UserMenuRow icon={<FaGamepad size={14} />} label={t('emulators.chooseExe')}
        onSelect={() => void choose(true)} />
      {emu.custom_path && (
        <UserMenuRow icon={<FaSync size={14} />} label={`${t('folders.emulatorPath')} · ${t('emulators.automatic')}`}
          onSelect={() => save('', emu.custom_data_directory)} />
      )}
      {(builds || extra).map((b) => (
        <UserMenuRow key={b.path}
          icon={emu.executable === b.path ? <FaCheck size={14} /> : <FaGamepad size={14} />}
          label={b.label} onSelect={() => save(b.path, emu.custom_data_directory)} />
      ))}
      <UserMenuRow icon={<FaFolderOpen size={14} />} label={t('emulators.dataFolder')}
        onSelect={() => void choose(false)} />
      {emu.custom_data_directory && (
        <UserMenuRow icon={<FaSync size={14} />} label={`${t('emulators.dataFolder')} · ${t('emulators.automatic')}`}
          onSelect={() => save(emu.custom_path, '')} />
      )}
    </>
  );
}
