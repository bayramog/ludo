/**
 * This shell's answers to Ludo's host contract: Steam's on-screen keyboard, the
 * application-lifetime controls we deliberately don't have as a plugin, and
 * what a Deck can do that a PC can't (and vice versa).
 *
 * Deliberately free of the widget kit, so it can be exercised on its own with
 * stubbed Steam globals — see desktop/tests/host-shell.test.mjs, which checks
 * both shells against the same contract.
 */
import { Router } from "@decky/ui";
import { addEventListener, removeEventListener } from "@decky/api";
import { launcher } from "./launcher";
import { focus } from "./focus";
import type {
  HostApp,
  HostCapabilities,
  HostEvents,
  HostKeyboard,
  HostShell,
  HostUpdates,
  LaunchSpec,
} from "./contract";

// Plugin code runs in Decky's SharedJSContext, so the keyboard manager and the
// document gamepad focus lives in both hang off the Big Picture window instance
// rather than off our own `window`. Reaching them is inherently Deck-shaped,
// which is exactly why it belongs here and not in the shared UI.
function vkm(): any {
  try {
    const win: any = (Router as any)?.WindowStore?.GamepadUIMainWindowInstance;
    return win?.VirtualKeyboardManager;
  } catch {
    return undefined;
  }
}

function gamepadUIDocument(): any {
  try {
    const win: any = (Router as any)?.WindowStore?.GamepadUIMainWindowInstance;
    return win?.BrowserWindow?.document;
  } catch {
    return undefined;
  }
}

// ── Steam's on-screen keyboard ──────────────────────────────────────────────
//
const keyboard: HostKeyboard = {
  available: true,

  /**
   * Summon the keyboard for an input that already has DOM focus.
   *
   * Normally DialogInput shows it by itself on focus. In the degraded
   * post-session state the focus context is inactive and the show is
   * suppressed even though the input has registered itself as the keyboard's
   * target, so we re-register and show it through the manager's own recovery
   * hook. gamescope never returns OS focus to the Steam window after a game
   * session (`document.hasFocus()` stays false), so `input.focus()` moves
   * activeElement WITHOUT firing a DOM focus event — DialogInput's own listener
   * never runs and nothing appears. Verified live on-device.
   */
  show(): void {
    setTimeout(() => {
      try {
        const manager = vkm();
        const doc = gamepadUIDocument();
        const input: any = doc?.activeElement;
        if (!manager || !input || input.tagName !== "INPUT") return;
        if (manager.m_bIsInlineVirtualKeyboardOpen?.m_currentValue) return;
        const ref = manager.CreateVirtualKeyboardRef?.({
          BIsElementValidForInput: () => doc.activeElement === input,
        });
        ref?.ShowVirtualKeyboard?.();
      } catch {
        /* ignore */
      }
    }, 150);
  },

  /**
   * Close it programmatically — used when Enter/R2 submits a wizard field, so
   * the keyboard doesn't linger over the next step. Method names verified
   * on-device: SetVirtualKeyboardDone is the "user finished" path,
   * SetVirtualKeyboardHidden the plain hide.
   */
  hide(): void {
    try {
      const manager = vkm();
      if (!manager) return;
      if (typeof manager.SetVirtualKeyboardDone === "function") manager.SetVirtualKeyboardDone();
      else manager.SetVirtualKeyboardHidden?.();
    } catch {
      /* ignore */
    }
  },

  isOpen(): boolean {
    try {
      return !!vkm()?.m_bIsInlineVirtualKeyboardOpen?.m_currentValue;
    } catch {
      return false;
    }
  },
};

// ── Application lifetime ────────────────────────────────────────────────────
//
// We are a plugin inside someone else's application: quitting and relaunching
// are not ours to do, and Decky Loader reloads updated plugins in place.
const app: HostApp = {
  async getKeepRunningInTray() { throw new Error("Tray residency is unavailable"); },
  async setKeepRunningInTray() { throw new Error("Tray residency is unavailable"); },
  async getOpenAtLogin() { throw new Error("Login startup is unavailable"); },
  async setOpenAtLogin() { throw new Error("Login startup is unavailable"); },
  quit() {},
  restart() {},
  reloadBackend() {},
  launchSpec(): LaunchSpec | null {
    return null;
  },
};

const capabilities: HostCapabilities = {
  trayResidency: false,
  loginAutostart: false,
  // Decky Loader unpacks the new plugin and reloads it; no restart, no
  // executable to swap.
  selfUpdate: false,
  updateStrategies: ["decky"],
  exit: false,
  // Steam is right here: tiles go through SteamClient's live API, not
  // shortcuts.vdf.
  shortcutTile: false,
  // SteamOS owns toast presentation.
  toastPlacement: false,
  rowScroll: false,
};

// Backend nudges arrive over Decky's own event bridge (decky.emit in main.py).
const events: HostEvents = {
  subscribe(fn) {
    const l = addEventListener<[string]>("ludo_changed", (topic) => fn(String(topic)));
    return () => removeEventListener("ludo_changed", l);
  },
};

type LoaderListener = (...args: unknown[]) => void;
type LoaderBackend = {
  call(route: string, ...args: string[]): Promise<unknown>;
  eventListeners: Map<string, Set<LoaderListener>>;
  addEventListener(event: string, listener: LoaderListener): void;
  removeEventListener(event: string, listener: LoaderListener): void;
};

const updates: HostUpdates = {
  async installPlugin(url, version, hooks) {
    const backend = (window as Window & { DeckyBackend?: LoaderBackend }).DeckyBackend;
    if (!url || !backend?.call || !backend.eventListeners?.get) return false;
    const prompt = "loader/add_plugin_install_prompt";
    const saved = Array.from(backend.eventListeners.get(prompt) ?? []);
    let timer: ReturnType<typeof setTimeout> | undefined;
    let restorePrompt = () => {};
    let onPrompt: LoaderListener = () => {};
    let onInfo: LoaderListener = () => {};
    let onFinish: LoaderListener = () => {};
    try {
      return await new Promise<boolean>((resolve, reject) => {
        let promptRestored = false;
        restorePrompt = () => {
          if (promptRestored) return;
          promptRestored = true;
          backend.removeEventListener(prompt, onPrompt);
          for (const listener of saved) backend.addEventListener(prompt, listener);
        };
        onPrompt = (...args) => {
          const [name, , requestId] = args;
          if (name !== "Ludo") {
            for (const listener of saved) listener(...args);
            return;
          }
          restorePrompt();
          if (typeof requestId !== "string") {
            reject(new Error("Invalid loader install request"));
            return;
          }
          backend.call("utilities/confirm_plugin_install", requestId).catch(reject);
        };
        onInfo = (percent) => {
          if (typeof percent === "number") hooks.progress(Math.max(0, Math.min(100, Math.round(percent))));
        };
        onFinish = (name) => {
          if (name === "Ludo") resolve(true);
        };
        backend.eventListeners.get(prompt)?.clear();
        backend.addEventListener(prompt, onPrompt);
        backend.addEventListener("loader/plugin_download_info", onInfo);
        backend.addEventListener("loader/plugin_download_finish", onFinish);
        timer = setTimeout(() => reject(new Error("Install timed out — check Decky before retrying")), 90000);
        hooks.beforeReload();
        backend.call("utilities/install_plugin", url, "Ludo", version, "").catch(reject);
      });
    } finally {
      if (timer !== undefined) clearTimeout(timer);
      restorePrompt();
      backend.removeEventListener(prompt, onPrompt);
      backend.removeEventListener("loader/plugin_download_info", onInfo);
      backend.removeEventListener("loader/plugin_download_finish", onFinish);
    }
  },
};

export const host: HostShell = {
  name: "decky",
  capabilities,
  keyboard,
  app,
  launcher,
  focus,
  events,
  updates,
  uiDocument: () => gamepadUIDocument() ?? document,
};
