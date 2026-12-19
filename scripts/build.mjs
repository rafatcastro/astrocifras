// Gera o Astrocifras.app desta máquina e o instala em /Applications (fecha o aberto, troca, abre).
import { execSync } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..");
const rodar = (cmd, cwd = raiz) => execSync(cmd, { cwd, stdio: "inherit", env: process.env });

// O rustup do Homebrew é keg-only: fora do PATH do terminal comum.
for (const p of ["/opt/homebrew/opt/rustup/bin", join(homedir(), ".cargo/bin")]) {
  if (existsSync(p)) process.env.PATH = `${p}:${process.env.PATH}`;
}

rodar("uv sync --frozen", join(raiz, "backend"));
rodar("uv run pytest -q", join(raiz, "backend"));
rodar("node --test src/diagrama.test.ts", join(raiz, "web"));
rodar("pnpm --filter astrocifras-web build");
if (!existsSync(join(raiz, "desktop/src-tauri/icons/icon.icns"))) {
  rodar("pnpm tauri icon icone.png -o src-tauri/icons", join(raiz, "desktop"));
}
rodar("pnpm tauri build --bundles app", join(raiz, "desktop"));

const app = join(raiz, "desktop/src-tauri/target/release/bundle/macos/Astrocifras.app");
const destino = "/Applications/Astrocifras.app";
try { execSync("osascript -e 'quit app \"Astrocifras\"'", { stdio: "ignore" }); } catch {}
try { execSync("pkill -f astrocifras-server", { stdio: "ignore" }); } catch {}
// Abrir antes de o antigo sair entrega a abertura a ele (instância única) e o app fica fechado.
for (let i = 0; i < 50; i++) {
  try { execSync("pgrep -f Astrocifras.app/Contents/MacOS", { stdio: "ignore" }); } catch { break; }
  execSync("sleep 0.2");
}
rmSync(destino, { recursive: true, force: true });
rodar(`ditto "${app}" "${destino}"`);
rodar(`open "${destino}"`);
console.log(`\nInstalado em ${destino} (bundle em ${app})`);
