import fs from "node:fs";

if (fs.existsSync("../docs/index.html")) {
  fs.copyFileSync("../docs/index.html", "public/workspace.html");
}
if (fs.existsSync("../docs/vendor")) {
  fs.cpSync("../docs/vendor", "public/vendor", { recursive: true });
}
if (fs.existsSync("../docs/dashboard")) {
  fs.cpSync("../docs/dashboard", "public/dashboard", { recursive: true });
}
