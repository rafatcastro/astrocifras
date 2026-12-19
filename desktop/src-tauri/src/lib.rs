// Sobe o servidor Python (o que tira as cifras) e leva a janela até ele.
//
// O app é só desta máquina: o backend é a pasta do repositório, com o venv que o `uv` mantém.
// Por isso o caminho entra no binário na compilação, em vez de o Python ir dentro do .app (1–2 GB com o PyTorch).

use std::collections::VecDeque;
use std::fs::{self, OpenOptions};
use std::io::{BufRead, BufReader, Write};
use std::net::TcpStream;
use std::os::unix::process::CommandExt;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;

use tauri::{AppHandle, Manager, RunEvent, Url};

// Dois "Tentar de novo" seguidos não podem rodar dois `uv sync` no mesmo venv.
static SINCRONIZANDO: Mutex<()> = Mutex::new(());

const BACKEND: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../backend");

#[derive(Default)]
struct Estado {
    filho: Mutex<Option<Child>>,
    // Cada subida tem uma geração: o fim de um processo antigo (o que "Tentar de novo" matou) não mexe na janela.
    geracao: AtomicU64,
}

fn home() -> PathBuf {
    PathBuf::from(std::env::var("HOME").unwrap_or_default())
}

fn achar_uv() -> Option<PathBuf> {
    let h = home();
    [
        PathBuf::from("/opt/homebrew/bin/uv"),
        PathBuf::from("/usr/local/bin/uv"),
        h.join(".local/bin/uv"),
        h.join(".cargo/bin/uv"),
    ]
    .into_iter()
    .find(|p| p.exists())
}

fn path_com_homebrew() -> String {
    // Aberto pelo Dock, o app não herda o PATH do terminal (ffmpeg, deno e git moram no Homebrew).
    format!("/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:{}", std::env::var("PATH").unwrap_or_default())
}

fn arquivo_de_log() -> PathBuf {
    let pasta = home().join("Library/Logs/Astrocifras");
    let _ = fs::create_dir_all(&pasta);
    pasta.join("server.log")
}

fn codificar(s: &str) -> String {
    s.bytes()
        .map(|b| match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => (b as char).to_string(),
            _ => format!("%{:02X}", b),
        })
        .collect()
}

fn mostrar_erro(app: &AppHandle, texto: &str) {
    if let Some(janela) = app.get_webview_window("main") {
        let url = format!("tauri://localhost/index.html?erro={}", codificar(texto));
        if let Ok(u) = Url::parse(&url) {
            let _ = janela.navigate(u);
        }
    }
}

fn subir(app: AppHandle) {
    let estado = app.state::<Estado>();
    let geracao = estado.geracao.fetch_add(1, Ordering::SeqCst) + 1;

    thread::spawn(move || {
        let ainda_vale = move |app: &AppHandle| app.state::<Estado>().geracao.load(Ordering::SeqCst) == geracao;
        let log = Arc::new(Mutex::new(
            OpenOptions::new().create(true).append(true).open(arquivo_de_log()).ok(),
        ));
        let ultimas = Arc::new(Mutex::new(VecDeque::<String>::new()));
        let anotar = {
            let log = log.clone();
            let ultimas = ultimas.clone();
            move |linha: &str| {
                if let Some(f) = log.lock().unwrap().as_mut() {
                    let _ = writeln!(f, "{linha}");
                }
                let mut u = ultimas.lock().unwrap();
                u.push_back(linha.to_string());
                if u.len() > 30 {
                    u.pop_front();
                }
            }
        };

        let Some(uv) = achar_uv() else {
            mostrar_erro(&app, "Não achei o uv. Instale com: brew install uv");
            return;
        };

        // Instala o que faltar no venv (na primeira vez demora; depois é instantâneo).
        let _vez = SINCRONIZANDO.lock().unwrap();
        if !ainda_vale(&app) {
            return;
        }
        anotar("== uv sync ==");
        let sync = Command::new(&uv)
            .args(["sync", "--frozen", "--project", BACKEND])
            .env("PATH", path_com_homebrew())
            .output();
        match sync {
            Ok(s) if s.status.success() => {}
            Ok(s) => {
                for l in String::from_utf8_lossy(&s.stderr).lines() {
                    anotar(l);
                }
                if ainda_vale(&app) {
                    mostrar_erro(&app, &ultimas.lock().unwrap().iter().cloned().collect::<Vec<_>>().join("\n"));
                }
                return;
            }
            Err(e) => {
                mostrar_erro(&app, &format!("Falha ao rodar o uv: {e}"));
                return;
            }
        }

        // O executável do venv direto, não `uv run`: matar o filho ao sair mata o Python, e não só o uv.
        let servidor = PathBuf::from(BACKEND).join(".venv/bin/astrocifras-server");
        let filho = Command::new(&servidor)
            .env("PATH", path_com_homebrew())
            .env("PYTHONUNBUFFERED", "1")
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            // Grupo próprio: ao sair, o app mata o grupo inteiro, com o Demucs que o servidor abriu.
            .process_group(0)
            .spawn();
        let mut filho = match filho {
            Ok(f) => f,
            Err(e) => {
                mostrar_erro(&app, &format!("Não consegui abrir {}: {e}", servidor.display()));
                return;
            }
        };
        let stdout = filho.stdout.take().unwrap();
        let stderr = filho.stderr.take().unwrap();
        {
            let estado = app.state::<Estado>();
            let mut atual = estado.filho.lock().unwrap();
            if !ainda_vale(&app) {
                matar(filho);
                return;
            }
            if let Some(antigo) = atual.replace(filho) {
                matar(antigo);
            }
        }
        drop(_vez);

        let anotar_err = anotar.clone();
        thread::spawn(move || {
            for l in BufReader::new(stderr).lines().map_while(Result::ok) {
                anotar_err(&l);
            }
        });

        for l in BufReader::new(stdout).lines().map_while(Result::ok) {
            anotar(&l);
            if let Some(url) = l.strip_prefix("ASTROCIFRAS_URL=") {
                let url = url.trim().to_string();
                let app = app.clone();
                let ainda_vale = ainda_vale.clone();
                // A linha sai antes de o uvicorn abrir a porta: navegar já daria "conexão recusada"
                // e a janela ficaria parada no carregando, com o servidor vivo.
                thread::spawn(move || {
                    let endereco = url.trim_start_matches("http://").to_string();
                    for _ in 0..300 {
                        if TcpStream::connect(&endereco).is_ok() {
                            break;
                        }
                        thread::sleep(std::time::Duration::from_millis(100));
                    }
                    if let (Some(janela), Ok(u)) = (app.get_webview_window("main"), Url::parse(&url)) {
                        if ainda_vale(&app) {
                            let _ = janela.navigate(u);
                        }
                    }
                });
            }
        }

        // stdout fechou: o servidor morreu.
        thread::sleep(std::time::Duration::from_millis(300));
        if ainda_vale(&app) {
            let texto = ultimas.lock().unwrap().iter().cloned().collect::<Vec<_>>().join("\n");
            mostrar_erro(&app, if texto.is_empty() { "O servidor fechou sem mensagem." } else { &texto });
        }
    });
}

fn matar(mut filho: Child) {
    // SIGTERM no grupo (o uvicorn fecha direito e o Demucs vai junto); o SIGKILL garante o resto.
    let _ = Command::new("/bin/kill").args(["-TERM", &format!("-{}", filho.id())]).status();
    for _ in 0..20 {
        if let Ok(Some(_)) = filho.try_wait() {
            return;
        }
        thread::sleep(std::time::Duration::from_millis(100));
    }
    let _ = Command::new("/bin/kill").args(["-KILL", &format!("-{}", filho.id())]).status();
    let _ = filho.wait();
}

fn parar(app: &AppHandle) {
    let filho = app.state::<Estado>().filho.lock().unwrap().take();
    if let Some(f) = filho {
        matar(f);
    }
}

#[tauri::command]
fn reiniciar(app: AppHandle) {
    parar(&app);
    if let Some(janela) = app.get_webview_window("main") {
        if let Ok(u) = Url::parse("tauri://localhost/index.html") {
            let _ = janela.navigate(u);
        }
    }
    subir(app);
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(j) = app.get_webview_window("main") {
                let _ = j.unminimize();
                let _ = j.set_focus();
            }
        }))
        .manage(Estado::default())
        .invoke_handler(tauri::generate_handler![reiniciar])
        .setup(|app| {
            subir(app.handle().clone());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("falha ao abrir o Astrocifras")
        .run(|app, evento| {
            if let RunEvent::Exit = evento {
                parar(app);
            }
        });
}
