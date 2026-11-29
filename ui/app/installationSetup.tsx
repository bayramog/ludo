import { useEffect, useRef, useState } from "react";
import { FileSelectionType, openFilePicker } from "@ludo/host";
import { GameActionButton, ScrollFade, V2SettingsSection } from "./kit";
import { getInstallationSetup, InstallationPreview, InstallationSetup, selectInstallationSetup } from "./rpc";
import { pickerStart } from "./pairing";
import { V2 } from "./theme";

export function InstallationSetupSection() {
  const [result, setResult] = useState<InstallationSetup | null>(null);
  const [preview, setPreview] = useState<InstallationPreview | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const roots = useRef<string[]>([]);
  const reload = async (reselectRoot = '') => {
    setBusy(true);
    setPreview(null);
    setMessage('');
    try {
      const reply = await getInstallationSetup(roots.current, reselectRoot);
      setResult(reply);
      if (!reply.success) setMessage(reply.message || 'Could not inspect installations.');
    } catch {
      setResult(null);
      setMessage('Could not inspect installations. Retry when the backend is available.');
    } finally { setBusy(false); }
  };
  useEffect(() => { void reload(); }, []);
  const browse = async () => {
    setBusy(true);
    try {
      const picked = await openFilePicker(FileSelectionType.FOLDER,
        pickerStart(preview?.root || result?.selected_root || ''), false, true);
      if (!picked?.realpath) return;
      if (roots.current.length >= 32 && !roots.current.includes(picked.realpath)) {
        setMessage('At most 32 installation folders can be inspected at once.');
        return;
      }
      roots.current = [...new Set([...roots.current, picked.realpath])];
      await reload(picked.realpath);
    } catch (error) {
      if (error instanceof Error && error.message === 'cancelled') return;
      setMessage('Folder picker could not open. Retry or skip installation diagnostics.');
    } finally { setBusy(false); }
  };
  const confirm = async () => {
    if (!preview) return;
    setBusy(true);
    setMessage('');
    try {
      const reply = await selectInstallationSetup(preview.root, preview.identity);
      if (reply.success) {
        setResult((old) => old ? { ...old, selected_root: reply.selected_root } : old);
        setMessage('Diagnostic selection remembered. Active emulator settings are unchanged.');
      } else setMessage(reply.message || 'Could not remember this selection. Retry.');
    } catch { setMessage('Could not remember this selection. Retry when the backend is available.'); }
    finally { setBusy(false); }
  };
  if ((!result && !message) || result?.enabled === false) return null;
  return (
    <V2SettingsSection title="Installation diagnostics">
      <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', width: '100%' }}>
        <div style={{ fontSize: '13px', color: V2.fg2 }}>
          {result?.notice || 'Inspect RetroBat folders before choosing a diagnostic profile. No frontend files are changed.'}
        </div>
        {!busy && result?.success && !result.profiles?.length && (
          <div>No installations found. If RetroBat is on an SD card or another drive, plug it in and use Refresh diagnostics, or choose the folder. You can continue without one.</div>
        )}
        <ScrollFade maxHeight="36vh" refresh={preview?.id || result?.profiles?.length || 0}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {result?.profiles?.map((profile) => (
              <GameActionButton key={profile.id} icon={null} variant="surface" disabled={busy}
                label={`${profile.name} (${profile.availability})${profile.root === result.selected_root ? ' - remembered' : ''}`}
                onClick={() => { setPreview(profile); setMessage(''); }} />
            ))}
            {preview && (
              <div aria-label="Installation preview" style={{ fontSize: '13px', lineHeight: 1.6, wordBreak: 'break-word' }}>
                <strong>Preview: {preview.root}</strong>
                <div>Frontend: {preview.frontend} | Runtime: {preview.runtime} | Owner: {preview.installer_owner}</div>
                {preview.version && <div>Inventory version: {preview.version}</div>}
                {Object.entries(preview.paths).map(([name, path]) => (
                  <div key={name}>{name}: {path.path} ({path.exists ? 'found' : 'missing'})</div>
                ))}
                <div>{preview.scope}</div>
                {Object.entries(preview.capabilities).map(([name, status]) => (
                  <div key={name}>{name}: {status.state === 'unknown' ? 'Unverified' : status.state === 'available' ? 'Available' : 'Unsupported'}
                    {' - '}{status.reason} (evidence: {status.evidence})</div>
                ))}
                {preview.warnings.map((warning) => <div key={warning}>{warning}</div>)}
                <div>{preview.effect}</div>
              </div>
            )}
          </div>
        </ScrollFade>
        <div role="status">{busy ? 'Inspecting...' : message}</div>
        <GameActionButton icon={null} variant="surface" label="Choose installation folder" disabled={busy} onClick={browse} />
        <GameActionButton icon={null} variant="surface" label="Refresh diagnostics" disabled={busy} onClick={() => { void reload(); }} />
        {preview && (
          <GameActionButton icon={null} variant="emphasized" label="Remember diagnostic selection"
            disabled={busy || preview.availability !== 'available'} onClick={confirm} />
        )}
      </div>
    </V2SettingsSection>
  );
}
