# ⚡ Affix Joiner (`affix-joiner`)

[![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Managed with uv](https://img.shields.io/badge/uv-managed-DE5FE9?style=flat-square&logo=astral&logoColor=white)](https://docs.astral.sh/uv/)
[![CLI: Click](https://img.shields.io/badge/CLI-Click-black?style=flat-square)](https://click.palletsprojects.com/)
[![Async: aiohttp](https://img.shields.io/badge/async-aiohttp-2C5BB4?style=flat-square)](https://docs.aiohttp.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)

> **A high-throughput, asynchronous CLI tool for batch affix manipulation and high-speed `http://` / `https://` protocol resolution.**

Built with `uv`, `click`, and `aiohttp`, **`affix-joiner`** reads lists of text or domains directly from your clipboard or a file, applies prefixes/suffixes or probes live web endpoints concurrently, and exports clean results back to disk or your clipboard.

---

## ✨ Key Capabilities

| Capability | Mechanism | Benefit |
| :--- | :--- | :--- |
| **Dual Input Pipelines** | System clipboard (`pyperclip`) or local text files (`pathlib`) | Zero-friction batch processing without manual copy-paste loops |
| **Idempotent Affixes** | Pre-strips existing affix occurrences before joining | Prevents duplicate prefixes/suffixes like `https://https://example.com` |
| **Async Protocol Probing** | `aiohttp` + `asyncio.Semaphore(100)` + `TCPConnector` | Resolves **10,000+ domains** in ~1–2 minutes without exhausting OS sockets |
| **Smart Pre-Filtering** | Signature-bound `@clean_target_url` regex decorator | Rejects malformed lines before initiating DNS or TCP connections |
| **Safe Output Routing** | Interactive overwrite prompts & direct clipboard write-back | Protects existing files while keeping CLI workflows fast |

---

## 📦 Requirements & Installation

### System & Runtime Prerequisites

| Requirement | Version / Details | Notes |
| :--- | :--- | :--- |
| **Python** | `>= 3.13` | Required by `pyproject.toml` |
| **Package Manager** | [`uv`](https://docs.astral.sh/uv/) *(Recommended)* | Uses `uv_build` backend |
| **Linux Clipboard Backend** | `wl-clipboard`, `xclip`, or `xsel` | Required by `pyperclip` on Wayland/X11 Linux desktops |

### Install via `uv`

1. **Clone the repository:**
   ```bash
   git clone https://github.com/dharun73/affix-joiner.git
   cd affix-joiner
   ```

2. **Install globally as a standalone CLI command:**
   ```bash
   uv tool install .
   ```

3. **Or run inside an isolated project environment:**
   ```bash
   uv sync
   uv run affix-joiner --help
   ```

*(Linux users: install a clipboard provider if not already present, e.g., `sudo apt install wl-clipboard` on Wayland or `sudo apt install xclip` on X11.)*

---

## 🛠️ CLI Reference

```bash
affix-joiner [OPTIONS]
```

### Option Groups & Flags

| Group | Short | Long Flag | Argument | Requirement | Description |
| :--- | :---: | :--- | :---: | :---: | :--- |
| **Input Source** | `-c` | `--extract-clipboard` | *Flag* | **Required** *(Pick 1)* | Read input lines directly from the system clipboard |
| **Input Source** | `-f` | `--extract-file` | `PATH` | **Required** *(Pick 1)* | Read input lines from an existing local text file |
| **Affix Pattern** | `-p` | `--prefix` | *Flag* | *With `-a` only* | Prepend `--affix` to the start of each line |
| **Affix Pattern** | `-s` | `--suffix` | *Flag* | *With `-a` only* | Append `--affix` to the end of each line |
| **Processing Mode** | `-a` | `--affix` | `TEXT` | **Required** *(Pick 1)* | Join the given string to every line using `-p` or `-s` |
| **Processing Mode** | `-w` | `--web` | *Flag* | **Required** *(Pick 1)* | Probe domains concurrently to resolve `http://` vs. `https://` |
| **Output Target** | `-o` | `--output` | `PATH` | *Optional* | Write output lines to a file (prompts before overwriting) |
| **Output Target** | `-l` | `--copy-output` | *Flag* | *Optional* | Copy final output lines back to the system clipboard |
| **Output Target** | `-d` | `--display-output` | *Flag* | *Optional* | Print the final output line by line in the terminal |

---

## 🚀 Usage Examples

| Goal | Command | What It Does |
| :--- | :--- | :--- |
| **Resolve clipboard URLs** | `affix-joiner -c -w -l` | Reads domains from clipboard, resolves `http://`/`https://`, and copies valid URLs back |
| **Batch-check 10k+ domains** | `affix-joiner -f domains.txt -w -o live.txt` | Probes all unique domains in `domains.txt` and writes active URLs to `live.txt` |
| **Prepend protocol prefix** | `affix-joiner -c -p -a "https://" -l` | Prepends `https://` to every clipboard line (avoiding duplicates) and copies back |
| **Append domain TLD** | `affix-joiner -f words.txt -s -a ".com" -o out.txt` | Appends `.com` to each line in `words.txt` and saves the result to `out.txt` |
| **Dual export (File + Clipboard)** | `affix-joiner -f urls.txt -w -o out.txt -l` | Resolves protocols, saves to `out.txt`, and copies results to clipboard simultaneously |
| **Triple export (File + Clipboard + Display)** | `affix-joiner -f urls.txt -w -o out.txt -l -d` | Resolves protocols, saves to `out.txt`, copies results to clipboard simultaneously and displays output line by line in the terminal |

---

## ⚙️ Architecture & Execution Pipeline

| Stage | Component | Behavior |
| :--- | :--- | :--- |
| **1. Ingestion** | `main()` | Extracts lines via `.splitlines()`, stripping trailing newlines (`\n`) cleanly. |
| **2. Deduplication** | `dict.fromkeys(urls)` | Eliminates duplicate domains in `--web` mode while preserving original input order. |
| **3. Validation** | `@clean_target_url` | Inspects bound arguments, strips protocols/slashes, and validates against compiled `DOMAIN_RE`. |
| **4. Async Probing** | `check_as_many_urls()` | Uses `ClientTimeout(total=5, connect=3)` and `TCPConnector(ttl_dns_cache=300)` across `Semaphore(100)`. |
| **5. Protocol Fallback** | `fetch_protocol()` | Sends `HEAD` to `http://` first to catch HTTPS redirects, falling back to `https://` if port 80 is closed. |
| **6. Export** | `write_file()` / `pyperclip` / `display_output` | Persists newline-delimited results to disk (with 3-attempt overwrite confirmation) clipboard, and/or terminal output. |

---

## 📁 Project Layout

<pre>
<b>affix-joiner/</b>
├── <b>LICENSE</b>
├── <b>pyproject.toml</b>          <i># uv_build metadata, Python >=3.13 & dependencies</i>
├── <b>README.md</b>               <i># Project documentation</i>
├── <b>uv.lock</b>                 <i># Locked dependency tree</i>
└── <b>src/</b>
    └── <b>affix_joiner/</b>
        ├── <b>__init__.py</b>     <i># Package initialization</i>
        └── <b>main.py</b>         <i># Click CLI, decorators & async HTTP runner</i>
</pre>

---

## 👤 Author & License

- **Author:** [dharun73](https://github.com/dharun73) (`ramdharun73@gmail.com`)
- **License:** MIT ([![License: MIT](...)](LICENSE))
