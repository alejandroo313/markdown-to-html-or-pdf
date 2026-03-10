from __future__ import annotations

import html
import os
import re
import shlex
import subprocess
from pathlib import Path, PurePosixPath
from uuid import uuid4

from flask import Flask, request, send_file

app = Flask(__name__)

APP_ROOT = Path(__file__).resolve().parent
DEFAULT_STYLE = APP_ROOT / "modules" / "styles.css"
DEFAULT_TEMPLATE = APP_ROOT / "modules" / "template.html"
DEFAULT_MERMAID_FILTER = APP_ROOT / "modules" / "mermaid.lua"
DEFAULT_LINK_FILTER = APP_ROOT / "modules" / "link-normalize.lua"
UPLOAD_ROOT = Path("/tmp/impresion-apuntes-uploads").resolve()
UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)


def _normalize_rel_path(user_path: str) -> str:
    raw = (user_path or "").strip().replace("\\", "/")
    rel = PurePosixPath(raw)
    if rel.is_absolute():
        raise ValueError("La ruta no puede ser absoluta")
    parts = [part for part in rel.parts if part not in {"", "."}]
    if any(part == ".." for part in parts):
        raise ValueError("La ruta no puede salir del directorio base")
    return PurePosixPath(*parts).as_posix() if parts else ""


def _source_root(source_id: str | None) -> Path:
    if not source_id:
        raise ValueError("Primero debes subir una carpeta de assets")

    root = (UPLOAD_ROOT / source_id).resolve()
    if not str(root).startswith(str(UPLOAD_ROOT)):
        raise ValueError("Identificador de subida inválido")
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError("La subida ya no está disponible")
    return root


def _resolve_source_path(source_id: str | None, user_path: str) -> Path:
    base = _source_root(source_id)
    rel = _normalize_rel_path(user_path)
    candidate = (base / rel).resolve() if rel else base.resolve()
    if not str(candidate).startswith(str(base)):
        raise ValueError("La ruta debe estar dentro de la subida")
    return candidate


def _save_upload_file(file_storage, target_path: Path) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    file_storage.save(target_path)


def _save_upload_folder(files, source_id: str) -> tuple[int, int]:
    source_root = _source_root(source_id)
    saved = 0
    skipped = 0

    for file in files:
        if not file or not file.filename:
            skipped += 1
            continue

        rel_name = _normalize_rel_path(file.filename)
        if not rel_name:
            skipped += 1
            continue

        destination = (source_root / rel_name).resolve()
        if not str(destination).startswith(str(source_root)):
            raise ValueError("Archivo inválido en la subida")

        _save_upload_file(file, destination)
        saved += 1

    return saved, skipped


def _build_command(
    input_md: Path,
    output_file: Path,
    output_format: str,
    source_root: Path,
    css_file: Path,
    template_file: Path,
    extra_lua_filters: list[Path],
    mermaid_enabled: bool,
    toc_enabled: bool,
    self_contained: bool,
) -> list[str]:
    resource_path = f"{input_md.parent}{os.pathsep}{source_root}"

    cmd = [
        "pandoc",
        str(input_md),
        "-f",
        "markdown+autolink_bare_uris+tex_math_dollars+tex_math_single_backslash+fenced_code_blocks+fenced_code_attributes+table_captions+pipe_tables",
        "-t",
        "html5",
        "-s",
        "--template",
        str(template_file),
        "--css",
        str(css_file),
        "--mathjax=https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js",
        "-o",
        str(output_file),
        "--resource-path",
        resource_path,
        "--metadata",
        f"pagetitle={input_md.stem}",
        "--lua-filter",
        str(DEFAULT_LINK_FILTER),
    ]

    for lua_filter in extra_lua_filters:
        cmd.extend(["--lua-filter", str(lua_filter)])

    if toc_enabled:
        cmd.extend(["--toc", "--toc-depth=3"])

    if self_contained:
        cmd.extend([
            "--embed-resources",
            "--standalone",
            "--request-header=User-Agent: impresion-apuntes/1.0 (local conversion tool)",
            "--request-header=Accept: image/*,*/*;q=0.8",
            "--request-header=Accept-Language: es-ES,es;q=0.9,en;q=0.8",
        ])

    if mermaid_enabled:
        cmd.extend([
            "--lua-filter",
            str(DEFAULT_MERMAID_FILTER),
            "-M",
            "enable-mermaid=true",
        ])

    if output_format == "pdf":
        cmd.extend(["--pdf-engine=weasyprint"])

    return cmd


def _safe_output_name(raw_name: str) -> str:
    name = Path((raw_name or "").strip()).name
    if not name:
        return "apuntes"
    stem = Path(name).stem
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", stem).strip("._-")
    return safe or "apuntes"


def _download_link(source_id: str | None, output_rel: str) -> str:
    if not output_rel or not source_id:
        return ""
    return (
        f'<div class="info"><strong>Descarga:</strong> '
        f'<a href="/download?source_id={html.escape(source_id)}&path={html.escape(output_rel)}">'
        f'Descargar archivo generado</a></div>'
    )


def _render_page(
    message: str = "",
    command: str = "",
    output_file: str = "",
    download_block: str = "",
    source_id: str = "",
    output_name: str = "apuntes",
    output_format: str = "html",
) -> str:
    file = open(APP_ROOT / "index.html", "r", encoding="utf-8")
    template = file.read()
    file.close()

    source_label = f"Subida activa ({source_id[:8]})" if source_id else "Sin subida activa"

    return (
        template
        .replace("{message}", message)
        .replace("{command}", command)
        .replace("{output_file}", output_file)
        .replace("{download_block}", download_block)
        .replace("{source_label}", html.escape(source_label))
        .replace("{source_id}", html.escape(source_id))
        .replace("{output_name}", html.escape(output_name))
        .replace("{output_format_html_selected}", "selected" if output_format == "html" else "")
        .replace("{output_format_pdf_selected}", "selected" if output_format == "pdf" else "")
    )


@app.get("/")
def index() -> str:
    return _render_page()


@app.post("/upload-assets")
def upload_assets() -> str:
    try:
        uploaded_files = request.files.getlist("assets_files")
        valid_files = [file for file in uploaded_files if file and file.filename]
        if not valid_files:
            return _render_page(message='<div class="info err"><strong>Error:</strong> Debes seleccionar una carpeta de assets.</div>')

        source_id = uuid4().hex
        target_root = (UPLOAD_ROOT / source_id).resolve()
        target_root.mkdir(parents=True, exist_ok=True)

        saved, skipped = _save_upload_folder(valid_files, source_id)
        if saved == 0:
            return _render_page(message='<div class="info err"><strong>Error:</strong> No se pudieron guardar archivos de assets.</div>')

        message = f'<div class="info ok"><strong>OK:</strong> Assets subidos: {saved}. Ignorados: {skipped}.</div>'
        return _render_page(message=message, source_id=source_id, output_name="apuntes", output_format="html")
    except Exception as exc:
        return _render_page(message=f'<div class="info err"><strong>Error:</strong> {html.escape(str(exc))}</div>')


@app.get("/download")
def download_output():
    try:
        source_id = request.args.get("source_id", "").strip() or None
        path = request.args.get("path", "").strip()
        file_path = _resolve_source_path(source_id, path)
        if not file_path.exists() or not file_path.is_file():
            raise FileNotFoundError("No existe el archivo solicitado")
        return send_file(file_path, as_attachment=True, download_name=file_path.name)
    except Exception as exc:
        return _render_page(message=f'<div class="info err"><strong>Error:</strong> {html.escape(str(exc))}</div>')


@app.post("/convert")
def convert() -> str:
    try:
        source_id = request.form.get("source_id", "").strip() or None
        source_root = _source_root(source_id)

        markdown_file = request.files.get("markdown_file")
        if not markdown_file or not markdown_file.filename:
            raise ValueError("Debes subir el fichero markdown de apuntes")

        output_format = request.form.get("output_format", "html").strip().lower()
        if output_format not in {"html", "pdf"}:
            output_format = "html"

        output_name = _safe_output_name(request.form.get("output_name", "apuntes"))
        extension = "pdf" if output_format == "pdf" else "html"
        output_rel = f"_outputs/{output_name}.{extension}"
        output_file = _resolve_source_path(source_id, output_rel)

        uploads_dir = (source_root / "_inputs").resolve()
        uploads_dir.mkdir(parents=True, exist_ok=True)

        markdown_name = Path(markdown_file.filename).name
        input_md = (uploads_dir / markdown_name).resolve()
        _save_upload_file(markdown_file, input_md)

        css_file_upload = request.files.get("css_file")
        template_file_upload = request.files.get("template_file")
        lua_filters_uploads = request.files.getlist("lua_filters")

        css_file = DEFAULT_STYLE
        if css_file_upload and css_file_upload.filename:
            css_name = Path(css_file_upload.filename).name
            css_file = (uploads_dir / css_name).resolve()
            _save_upload_file(css_file_upload, css_file)

        template_file = DEFAULT_TEMPLATE
        if template_file_upload and template_file_upload.filename:
            template_name = Path(template_file_upload.filename).name
            template_file = (uploads_dir / template_name).resolve()
            _save_upload_file(template_file_upload, template_file)

        extra_lua_filters: list[Path] = []
        for lua_file in lua_filters_uploads:
            if lua_file and lua_file.filename:
                lua_name = Path(lua_file.filename).name
                lua_path = (uploads_dir / lua_name).resolve()
                _save_upload_file(lua_file, lua_path)
                extra_lua_filters.append(lua_path)

        toc_enabled = "toc" in request.form
        mermaid_enabled = "mermaid" in request.form
        self_contained = "self_contained" in request.form

        output_file.parent.mkdir(parents=True, exist_ok=True)

        cmd = _build_command(
            input_md=input_md,
            output_file=output_file,
            output_format=output_format,
            source_root=source_root,
            css_file=css_file,
            template_file=template_file,
            extra_lua_filters=extra_lua_filters,
            mermaid_enabled=mermaid_enabled,
            toc_enabled=toc_enabled,
            self_contained=self_contained,
        )

        process = subprocess.run(cmd, capture_output=True, text=True, check=False)
        shell_cmd = " ".join(shlex.quote(part) for part in cmd)

        if process.returncode != 0:
            message = f'<div class="info err"><strong>Error:</strong> {html.escape(process.stderr or process.stdout or "Pandoc falló sin salida")}</div>'
            command = f'<div class="info"><strong>Comando:</strong>\n{html.escape(shell_cmd)}</div>'
            return _render_page(
                message=message,
                command=command,
                source_id=source_id or "",
                output_name=output_name,
                output_format=output_format,
            )

        message = '<div class="info ok"><strong>OK:</strong> Conversión completada.</div>'
        command = f'<div class="info"><strong>Comando:</strong>\n{html.escape(shell_cmd)}</div>'
        output_info = f'<div class="info"><strong>Archivo generado:</strong> {html.escape(str(output_file))}</div>'
        return _render_page(
            message=message,
            command=command,
            output_file=output_info,
            download_block=_download_link(source_id, output_rel),
            source_id=source_id or "",
            output_name=output_name,
            output_format=output_format,
        )

    except Exception as exc:
        return _render_page(message=f'<div class="info err"><strong>Error:</strong> {html.escape(str(exc))}</div>')


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
