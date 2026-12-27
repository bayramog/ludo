// Exercise Windows discovery against the shipped UI without touching a real
// installation. The only desktop API stub is the native file dialog.
import test, { describe } from "node:test";
import assert from "node:assert/strict";
import { distIsBuilt, launchBrowser, openRoute, startServer } from "./support/render-harness.mjs";
import { RPC_FIXTURES } from "./support/fixtures.mjs";

let playwright;
try { playwright = await import("playwright"); } catch { /* optional dependency */ }
const skip = !playwright ? "playwright is not installed" : !distIsBuilt() ? "run npm run build" : false;
const data = "D:\\Oyun Arşivi\\Veriler";
const exe = "D:\\Oyun Arşivi\\Taşınabilir\\pcsx2-qt.exe";
const status = {
  success: true, windows: true, installed: false, kind: "none",
  standalone: [{ key: "pcsx2", name: "PCSX2", installed: false, platforms: [] }],
  // Even a stale Linux hint should not appear on this device.
  emulator_install: { available: false, flatpak: false, name: "RetroDECK" },
  windows_emulators: [{
    key: "pcsx2", name: "PCSX2", executable: "", custom_path: "",
    data_directory: data, custom_data_directory: data,
  }, {
    key: "ryujinx", name: "Ryujinx", executable: "", custom_path: "",
    data_directory: data, custom_data_directory: data, save_directory: data + "\\bis\\user\\save",
  }],
};

async function onPage(path, method, run) {
  const srv = await startServer({ fixtures: {
    // Start from a clean profile: no Linux install or rollback history.
    get_config: { ...RPC_FIXTURES.get_config, windows: true },
    get_emulator_status: status,
    list_emulator_builds: { success: true, builds: [], selected: "" },
  } });
  let browser, r;
  try {
    browser = await launchBrowser(playwright);
    r = await openRoute(browser, srv.origin, path);
    const calls = [];
    await r.page.route("**/api/" + method, (route) => {
      calls.push(route.request().postDataJSON().args);
      return route.fulfill({ json: { result: status } });
    });
    await r.page.evaluate(({ exe, data }) => {
      window.__rommDesktop = { ...window.__rommDesktop,
        pickFolder: async ({ includeFiles }) => includeFiles ? exe : data };
    }, { exe, data });
    assert.doesNotMatch((await r.probe()).text, /Flatpak|RetroDECK|AppImage/i);
    await run(r, calls);
    assert.deepEqual(r.errors, []);
  } finally {
    await r?.close();
    await browser?.close();
    await srv.close();
  }
}

describe("Windows emulator paths", { skip }, () => {
  test("choose an undetected standalone without RetroArch, preserving its data folder", () =>
    onPage("/romm-sync-emulators", "set_windows_emulator_paths", async (r, calls) => {
      assert.equal((await r.probe()).text.match(/PCSX2/g)?.length, 1);
      await r.activateText("PCSX2");
      await r.activateText("Choose an .exe file");
      assert.deepEqual(calls, [["pcsx2", exe, data]]);
    }));

  test("scanning a portable tree waits for the user to select a result", () =>
    onPage("/romm-sync-emulators", "set_windows_emulator_paths", async (r, calls) => {
      const path = data + "\\A\\B\\Ryujinx.exe";
      const scans = [];
      await r.page.route("**/api/scan_windows_emulators", (route) => {
        scans.push(route.request().postDataJSON().args);
        return route.fulfill({ json: { result: {
          success: true, truncated: true, builds: [{ path, label: "Ryujinx nightly" }],
        } } });
      });
      await r.activateText("Ryujinx");
      assert.ok((await r.probe()).text.includes(data + "\\bis\\user\\save"));
      await r.activateText("Search a drive or folder");
      await r.page.getByText("Ryujinx nightly").first().waitFor();
      assert.deepEqual(scans, [["ryujinx", data]]);
      assert.deepEqual(calls, []);
      assert.match((await r.probe()).text, /Some folders could not be searched/);
      await r.activateText("Ryujinx nightly");
      assert.deepEqual(calls, [["ryujinx", path, data]]);
    }));

  test("RetroArch portable results go through library settings", () =>
    onPage("/romm-sync-settings", "set_library_paths", async (r, calls) => {
      const path = data + "\\RetroArch.exe";
      const scans = [];
      await r.page.route("**/api/scan_windows_emulators", (route) => {
        scans.push(route.request().postDataJSON().args);
        return route.fulfill({ json: { result: {
          success: true, builds: [{ path, label: "RetroArch USB" }],
        } } });
      });
      // The general instructions also mention this filename.
      await r.page.getByText("RetroArch.exe", { exact: true }).click();
      await r.page.getByText("Search a drive or folder", { exact: false }).first().waitFor();
      await r.activateText("Search a drive or folder");
      await r.page.getByText("RetroArch USB").first().waitFor();
      assert.deepEqual(scans, [["retroarch", data]]);
      assert.deepEqual(calls, []);
      await r.activateText("RetroArch USB");
      assert.deepEqual(calls, [[null, null, null, path, null, null, null]]);
    }));

  test("save states have a separate folder and manual updates replace the Linux updater", () =>
    onPage("/romm-sync-settings", "set_library_paths", async (r, calls) => {
      const { text } = await r.probe();
      assert.match(text, /Install new Windows versions manually/);
      assert.match(text, /RetroArch cores folder/);
      assert.match(text, /RetroArch configuration folder/);
      await r.activateText("Save state folder");
      await r.activateText("Choose a folder");
      assert.deepEqual(calls, [[null, null, null, null, null, data, null]]);
    }));
});
