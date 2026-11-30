const { build } = require("./package.json");

module.exports = {
  ...build,
  extends: null,
  artifactName: "Ludo-v${version}-win-x64-portable.zip",
  extraResources: [
    ...build.extraResources,
    { from: "runtime/notices", to: "notices" },
  ],
  win: {
    target: [{ target: "nsis", arch: ["x64"] }, { target: "zip", arch: ["x64"] }],
  },
  nsis: {
    include: "build/installer.nsh",
    artifactName: "Ludo-v${version}-win-x64-setup.exe",
    oneClick: true,
    perMachine: false,
    allowElevation: false,
    deleteAppDataOnUninstall: false,
    runAfterFinish: false,
    license: "../LICENSE",
  },
};
