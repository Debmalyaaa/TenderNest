import fs from "node:fs";
fs.copyFileSync("../docs/index.html", "public/workspace.html");
fs.cpSync("../docs/vendor", "public/vendor", { recursive: true });
