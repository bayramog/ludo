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

const cemuExe = "E:\\Tools\\Cemu\\Cemu.exe";
const mlc = "F:\\Kayıtlar\\Wii U";
const cemu = {
  key: "cemu", name: "Cemu", executable: cemuExe, custom_path: cemuExe,
  data_directory: "E:\\Tools\\Cemu\\portable", custom_data_directory: "",
  settings_file: "E:\\Tools\\Cemu\\portable\\settings.xml",
  mlc_directory: mlc, save_directory: mlc + "\\usr\\save",
};

async function onPage(path, method, run, emulatorStatus = status) {
  const srv = await startServer({ fixtures: {
    // Start from a clean profile: no Linux install or rollback history.
    get_config: { ...RPC_FIXTURES.get_config, windows: true },
    get_emulator_status: emulatorStatus,
    list_emulator_builds: { success: true, builds: [], selected: "" },
  } });
  let browser, r;
  try {
    browser = await launchBrowser(playwright);
    r = await openRoute(browser, srv.origin, path);
    const calls = [];
    await r.page.route("**/api/" + method, (route) => {
      calls.push(route.request().postDataJSON().args);
      return route.fulfill({ json: { result: emulatorStatus } });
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

  test("PCSX2 shows Windows card, state and BIOS folders and explains older builds", () =>
    onPage("/romm-sync-emulators", "set_windows_emulator_paths", async (r, calls) => {
      await r.activateText("PCSX2");
      const text = (await r.probe()).text;
      for (const expected of ["-gamecfg", "v2.9.80", "E:\\Cards", "F:\\BIOS", "G:\\States"]) {
        assert.ok(text.includes(expected), expected);
      }
      assert.deepEqual(calls, []);
    }, { ...status, windows_emulators: [{ ...status.windows_emulators[0], executable: exe,
      bios_directory: "F:\\BIOS", memory_card_directory: "E:\\Cards",
      state_directory: "G:\\States", gamecfg: false }] }));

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

  test("Cemu keeps settings in portable and accepts an MLC on a different drive", () =>
    onPage("/romm-sync-emulators", "set_windows_emulator_paths", async (r, calls) => {
      await r.activateText("Cemu");
      const { text } = await r.probe();
      assert.ok(text.includes(cemu.settings_file));
      assert.ok(text.includes("MLC · " + mlc));
      assert.ok(text.includes(cemu.save_directory));
      assert.match(text, /with -m/);
      await r.activateText("MLC folder");
      assert.deepEqual(calls, [["cemu", cemuExe, data]]);
    }, { ...status, windows_emulators: [cemu] }));

  test("Cemu can clear a legacy data path without treating it as an MLC", () =>
    onPage("/romm-sync-emulators", "set_windows_emulator_paths", async (r, calls) => {
      await r.activateText("Cemu");
      const { text } = await r.probe();
      assert.ok(text.includes("Previous data folder · " + data));
      assert.ok(!text.includes("MLC · " + data));
      assert.deepEqual(calls, []);
      await r.activateText("MLC folder · Automatic");
      assert.deepEqual(calls, [["cemu", cemuExe, ""]]);
    }, { ...status, windows_emulators: [
      { ...cemu, mlc_directory: "", save_directory: "", path_error: true, legacy_data_directory: data },
    ] }));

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
