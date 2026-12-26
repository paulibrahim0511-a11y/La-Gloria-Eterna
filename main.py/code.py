from __future__ import annotations

import gzip
import json
import random
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.utils import platform

APP_TITLE = "La Gloria Eterna"
BASE_DIR = Path(__file__).resolve().parent
CORE_DIR = BASE_DIR / "core"

for _p in (CORE_DIR, BASE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

try:
    from season_engine import simulate_full_season
except ImportError:

    @dataclass
    class _SimSummary:
        season: int
        lines: list[str]
        awards: dict[str, Any]

    def simulate_full_season(dataset: dict[str, Any], season: int, rng: random.Random) -> _SimSummary:
        comps = dataset.get("competitions", {})
        clubs = list(dataset.get("clubs", {}).keys()) or ["CLB_JUV", "CLB_INT"]
        lines = [f"Temporada {season} (demo):"]
        for cid, meta in comps.items():
            champ = rng.choice(clubs)
            runner = rng.choice([c for c in clubs if c != champ] or clubs)
            dataset.setdefault("trophy_history", {}).setdefault(cid, []).append(
                {
                    "season": season,
                    "champion_id": champ,
                    "runner_up_id": runner,
                    "decided_by": "points",
                    "note": "sim demo",
                }
            )
            lines.append(f"  {meta.get('name', cid)} -> {champ}")
        awards = {
            "ballon_dor": {"name": "Dušan Vlahović", "club_name": "Juventus FC", "score": 41.2},
            "best_goalkeeper": {"name": "Guardameta Demo", "club_name": "Inter Milan", "score": 9.3},
            "golden_boot": {"name": "Dušan Vlahović", "club_name": "Juventus FC", "goals": 27, "assists": 8},
        }
        dataset.setdefault("awards_history", {})[str(season)] = awards
        return _SimSummary(season=season, lines=lines, awards=awards)


try:
    from squad_lifecycle import run_squad_lifecycle
except ImportError:

    @dataclass
    class _LifecycleReport:
        season: int
        lines: list[str]

    def run_squad_lifecycle(dataset: dict[str, Any], season: int, rng: random.Random) -> _LifecycleReport:
        clubs = list(dataset.get("clubs", {}).keys()) or ["CLB_JUV", "CLB_SC"]
        entry = {
            "season": season,
            "type": "transfer",
            "player_name": f"Talento #{rng.randint(10, 99)}",
            "from_club_name": clubs[0],
            "to_club_name": clubs[-1],
            "fee_m": 15.0,
        }
        dataset.setdefault("transfer_history", []).append(entry)
        return _LifecycleReport(season=season, lines=[f"Mercado {season}: 1 movimiento demo."])


try:
    from save_diagnostics import export_summary_csv, export_summary_json, verify_save_integrity
except ImportError:

    @dataclass
    class _DiagReport:
        ok: bool
        file_exists: bool
        file_size_bytes: int
        counts: dict[str, int]
        errors: list[str]
        warnings: list[str]

        def format_text(self) -> str:
            return (
                f"Estado: {'OK' if self.ok else 'ERRORES'}\n"
                f"Archivo existe: {self.file_exists} ({self.file_size_bytes} bytes)\n"
                f"Conteos: {self.counts}\n"
                f"Avisos: {self.warnings or ['Ninguno']}"
            )

    def verify_save_integrity(save_path: Path, dataset: dict[str, Any]) -> _DiagReport:
        exists = save_path.is_file()
        return _DiagReport(
            ok=True,
            file_exists=exists,
            file_size_bytes=save_path.stat().st_size if exists else 0,
            counts={
                "competitions": len(dataset.get("competitions", {})),
                "clubs": len(dataset.get("clubs", {})),
                "players": len(dataset.get("players", {})),
                "transfers": len(dataset.get("transfer_history", [])),
                "retirements": len(dataset.get("retirement_history", [])),
            },
            errors=[],
            warnings=[] if exists else ["Aún no se ha generado el archivo .json.gz."],
        )

    def export_summary_json(output_path: Path, dataset: dict[str, Any], **_: Any) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_path

    def export_summary_csv(output_path: Path, dataset: dict[str, Any]) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        lines = ["competition_id,season,champion_id,runner_up_id,note"]
        for cid, entries in dataset.get("trophy_history", {}).items():
            for e in entries:
                lines.append(
                    f"{cid},{e.get('season','')},{e.get('champion_id','')},{e.get('runner_up_id','')},{e.get('note','')}"
                )
        output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return output_path


def _norm(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text.strip().lower())
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def build_sample_dataset() -> dict[str, Any]:
    """Dataset de demostración para La Gloria Eterna."""
    return {
        "competitions": {
            "ITA_1D": {"id": "ITA_1D", "name": "Serie A", "type": "league", "tier": 1},
            "ITA_CUP": {"id": "ITA_CUP", "name": "Coppa Italia", "type": "cup", "tier": 1},
            "PER_1D": {"id": "PER_1D", "name": "Liga 1", "type": "league", "tier": 1},
            "UCL": {"id": "UCL", "name": "UEFA Champions League", "type": "continental", "tier": 1},
            "LIB": {"id": "LIB", "name": "Copa Libertadores", "type": "continental", "tier": 1},
            "UEFA_SUPERCUP": {"id": "UEFA_SUPERCUP", "name": "Supercopa UEFA", "type": "supercup"},
        },
        "clubs": {
            "CLB_JUV": {
                "id": "CLB_JUV",
                "name": "Juventus FC",
                "division_id": "ITA_1D",
                "reputation": 90,
                "crest_path": "crests/CLB_JUV.png",
            },
            "CLB_INT": {
                "id": "CLB_INT",
                "name": "Inter Milan",
                "division_id": "ITA_1D",
                "reputation": 91,
                "crest_path": "crests/CLB_INT.png",
            },
            "CLB_MIL": {
                "id": "CLB_MIL",
                "name": "AC Milan",
                "division_id": "ITA_1D",
                "reputation": 88,
                "crest_path": "crests/CLB_MIL.png",
            },
            "CLB_NAP": {
                "id": "CLB_NAP",
                "name": "SSC Napoli",
                "division_id": "ITA_1D",
                "reputation": 87,
                "crest_path": "crests/CLB_NAP.png",
            },
            "CLB_SC": {
                "id": "CLB_SC",
                "name": "Sporting Cristal",
                "division_id": "PER_1D",
                "reputation": 78,
                "crest_path": "crests/CLB_SC.png",
            },
            "CLB_UNI": {
                "id": "CLB_UNI",
                "name": "Universitario",
                "division_id": "PER_1D",
                "reputation": 77,
                "crest_path": "crests/CLB_UNI.png",
            },
            "CLB_RMA": {
                "id": "CLB_RMA",
                "name": "Real Madrid",
                "division_id": "UCL",
                "reputation": 95,
                "crest_path": "crests/CLB_RMA.png",
            },
            "CLB_FLA": {
                "id": "CLB_FLA",
                "name": "Flamengo",
                "division_id": "LIB",
                "reputation": 84,
                "crest_path": "crests/CLB_FLA.png",
            },
        },
        "players": {
            "PLY_VLAH": {"id": "PLY_VLAH", "name": "Dušan Vlahović", "club_id": "CLB_JUV", "position": "FWD", "age": 26},
            "PLY_ZHEG": {"id": "PLY_ZHEG", "name": "Edon Zhegrova", "club_id": "CLB_JUV", "position": "MID", "age": 27},
            "PLY_CR7": {"id": "PLY_CR7", "name": "Cristiano Ronaldo", "club_id": "CLB_RMA", "position": "FWD", "age": 41},
        },
        "trophy_history": {
            "ITA_1D": [
                {"season": 2025, "champion_id": "CLB_INT", "runner_up_id": "CLB_JUV", "decided_by": "points", "note": "89 pts"}
            ],
            "PER_1D": [
                {"season": 2025, "champion_id": "CLB_SC", "runner_up_id": "CLB_UNI", "decided_by": "points", "note": "Final nacional"}
            ],
        },
        "awards_history": {
            "2025": {
                "ballon_dor": {"player_id": "PLY_VLAH", "name": "Dušan Vlahović", "club_name": "Juventus FC", "score": 40.8},
                "best_goalkeeper": {"player_id": "PLY_GK1", "name": "Guardameta Demo", "club_name": "Inter Milan", "score": 9.1},
                "golden_boot": {"player_id": "PLY_VLAH", "name": "Dušan Vlahović", "club_name": "Juventus FC", "goals": 26, "assists": 7},
            }
        },
        "transfer_history": [
            {
                "season": 2025,
                "type": "transfer",
                "player_id": "PLY_ZHEG",
                "player_name": "Edon Zhegrova",
                "from_club_name": "Lille",
                "to_club_name": "Juventus FC",
                "fee_m": 22.0,
            }
        ],
        "retirement_history": [],
    }


def save_dataset_gz(save_path: Path, dataset: dict[str, Any], season: int) -> Path:
    save_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "game": APP_TITLE,
        "season": season,
        "trophy_history": dataset.get("trophy_history", {}),
        "awards_history": dataset.get("awards_history", {}),
        "transfer_history": dataset.get("transfer_history", []),
        "retirement_history": dataset.get("retirement_history", []),
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    with gzip.open(save_path, "wb") as fh:
        fh.write(raw)
    return save_path


def load_dataset_gz_merge(save_path: Path, dataset: dict[str, Any]) -> int | None:
    if not save_path.is_file():
        return None
    with gzip.open(save_path, "rt", encoding="utf-8") as fh:
        payload = json.load(fh)
    for key in ("trophy_history", "awards_history"):
        if isinstance(payload.get(key), dict):
            dataset.setdefault(key, {}).update(payload[key])
    for key in ("transfer_history", "retirement_history"):
        if isinstance(payload.get(key), list):
            dataset[key] = payload[key]
    season = payload.get("season")
    return int(season) if season is not None else None


class CompetitionScreen(Screen):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="competition", **kwargs)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        controls = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self.comp_spinner = Spinner(text="Selecciona torneo", values=[])
        self.comp_spinner.bind(text=lambda _s, _v: self.refresh())
        controls.add_widget(self.comp_spinner)

        sim_btn = Button(text="Simular", size_hint_x=None, width=dp(96))
        sim_btn.bind(on_release=lambda _b: App.get_running_app().simulate_next_season())
        controls.add_widget(sim_btn)
        root.add_widget(controls)

        self.header_lbl = Label(text="Clubes", size_hint_y=None, height=dp(26), halign="left", valign="middle")
        self.header_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self.header_lbl)

        self.clubs_scroll = ScrollView(size_hint=(1, 0.55))
        self.clubs_box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.clubs_box.bind(minimum_height=self.clubs_box.setter("height"))
        self.clubs_scroll.add_widget(self.clubs_box)
        root.add_widget(self.clubs_scroll)

        self.log_lbl = Label(text="Listo para simular.", size_hint_y=0.35, halign="left", valign="top")
        self.log_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self.log_lbl)
        self.add_widget(root)

    def refresh(self) -> None:
        app = App.get_running_app()
        comps = app.dataset.get("competitions", {})
        clubs = app.dataset.get("clubs", {})
        labels = [f"{cid}: {meta.get('name', cid)}" for cid, meta in comps.items()]
        self.comp_spinner.values = labels
        if labels and self.comp_spinner.text not in labels:
            self.comp_spinner.text = labels[0]

        comp_id = self.comp_spinner.text.split(":", 1)[0] if ":" in self.comp_spinner.text else ""
        meta = comps.get(comp_id, {})
        self.header_lbl.text = f"{meta.get('name', 'Clubes')} · {meta.get('type', '')}"

        self.clubs_box.clear_widgets()
        rows = sorted(clubs.items(), key=lambda kv: -float(kv[1].get("reputation", 0)))
        for cid, clb in rows:
            self.clubs_box.add_widget(
                Button(
                    text=f"{cid}  |  {clb.get('name', cid)}  |  Rep {clb.get('reputation', 75)}",
                    size_hint_y=None,
                    height=dp(40),
                )
            )
        self.log_lbl.text = "\n".join(app.sim_log[-8:]) or "Sin simulaciones aún."


class PalmaresScreen(Screen):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="palmares", **kwargs)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        self.comp_spinner = Spinner(text="Competición", values=[], size_hint_y=None, height=dp(44))
        self.comp_spinner.bind(text=lambda _s, _v: self.refresh())
        root.add_widget(self.comp_spinner)

        holder_row = BoxLayout(size_hint_y=None, height=dp(68), spacing=dp(10))
        self.crest_img = KivyImage(size_hint=(None, None), size=(dp(56), dp(56)))
        holder_row.add_widget(self.crest_img)
        self.holder_lbl = Label(text="Campeón vigente: —", halign="left", valign="middle")
        self.holder_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        holder_row.add_widget(self.holder_lbl)
        root.add_widget(holder_row)

        self.list_scroll = ScrollView()
        self.list_box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        self.list_scroll.add_widget(self.list_box)
        root.add_widget(self.list_scroll)
        self.add_widget(root)

    def _resolve_crest(self, club_id: str) -> str:
        app = App.get_running_app()
        club = app.dataset.get("clubs", {}).get(club_id, {})
        rel = club.get("crest_path") or f"crests/{club_id}.png"
        for candidate in (
            app.assets_root / rel,
            app.assets_root / "crests" / "default_crest.png",
            app.assets_root / "default_crest.png",
        ):
            if candidate.is_file():
                return str(candidate)
        return ""

    def refresh(self) -> None:
        app = App.get_running_app()
        comps = app.dataset.get("competitions", {})
        clubs = app.dataset.get("clubs", {})
        labels = [f"{cid}: {meta.get('name', cid)}" for cid, meta in comps.items()]
        self.comp_spinner.values = labels
        if labels and self.comp_spinner.text not in labels:
            self.comp_spinner.text = labels[0]

        comp_id = self.comp_spinner.text.split(":", 1)[0] if ":" in self.comp_spinner.text else ""
        entries = list(app.dataset.get("trophy_history", {}).get(comp_id, []))
        entries.sort(key=lambda e: -int(e.get("season", 0)))

        self.list_box.clear_widgets()
        if not entries:
            self.holder_lbl.text = "Campeón vigente: sin títulos aún"
            self.crest_img.source = ""
            return

        top = entries[0]
        champ_id = str(top.get("champion_id", ""))
        champ_name = clubs.get(champ_id, {}).get("name", champ_id)
        self.holder_lbl.text = f"Campeón vigente ({top.get('season')}): {champ_name}"
        crest_src = self._resolve_crest(champ_id)
        if crest_src:
            self.crest_img.source = crest_src
            self.crest_img.reload()

        for entry in entries:
            c_id = str(entry.get("champion_id", ""))
            r_id = str(entry.get("runner_up_id", ""))
            c_name = clubs.get(c_id, {}).get("name", c_id)
            r_name = clubs.get(r_id, {}).get("name", r_id)
            self.list_box.add_widget(
                Button(
                    text=f"{entry.get('season')} · {c_name} (vs {r_name}) · {entry.get('note', '')}",
                    size_hint_y=None,
                    height=dp(44),
                )
            )


class AwardsScreen(Screen):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="awards", **kwargs)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        self.season_spinner = Spinner(text="Temporada", values=[], size_hint_y=None, height=dp(44))
        self.season_spinner.bind(text=lambda _s, _v: self.refresh())
        root.add_widget(self.season_spinner)

        self.cards_lbl = Label(text="Sin premios registrados.", size_hint_y=None, height=dp(110), halign="left", valign="top")
        self.cards_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self.cards_lbl)

        self.search_input = TextInput(hint_text="Buscar jugador o club...", multiline=False, size_hint_y=None, height=dp(42))
        self.search_input.bind(text=lambda _i, _v: self.refresh())
        root.add_widget(self.search_input)

        self.results_scroll = ScrollView()
        self.results_box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.results_box.bind(minimum_height=self.results_box.setter("height"))
        self.results_scroll.add_widget(self.results_box)
        root.add_widget(self.results_scroll)
        self.add_widget(root)

    def refresh(self) -> None:
        app = App.get_running_app()
        history: dict[str, Any] = app.dataset.get("awards_history", {})
        seasons = sorted(history.keys(), reverse=True)
        self.season_spinner.values = seasons
        if seasons and self.season_spinner.text not in seasons:
            self.season_spinner.text = seasons[0]

        awards = history.get(self.season_spinner.text, {})
        if isinstance(awards, dict) and awards:
            bd = awards.get("ballon_dor") or {}
            gk = awards.get("best_goalkeeper") or {}
            gb = awards.get("golden_boot") or {}
            self.cards_lbl.text = (
                f"Balón de Oro: {bd.get('name', '—')} ({bd.get('score', '—')})\n"
                f"Mejor Portero: {gk.get('name', '—')} ({gk.get('score', '—')})\n"
                f"Bota de Oro: {gb.get('name', '—')} ({gb.get('goals', 0)} goles)"
            )
        else:
            self.cards_lbl.text = "Sin premios registrados."

        query = _norm(self.search_input.text)
        self.results_box.clear_widgets()
        if not query:
            return
        for yr, payload in sorted(history.items(), reverse=True):
            if not isinstance(payload, dict):
                continue
            for key, label in (("ballon_dor", "Balón de Oro"), ("best_goalkeeper", "Mejor Portero"), ("golden_boot", "Bota de Oro")):
                winner = payload.get(key)
                if not isinstance(winner, dict):
                    continue
                if query in _norm(f"{winner.get('name', '')} {winner.get('club_name', '')}"):
                    self.results_box.add_widget(
                        Button(
                            text=f"{yr} · {label}: {winner.get('name', '—')} ({winner.get('club_name', '')})",
                            size_hint_y=None,
                            height=dp(40),
                        )
                    )


class MarketScreen(Screen):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="market", **kwargs)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        self.filter_spinner = Spinner(
            text="todos",
            values=["todos", "transfer", "youth_promotion", "retirement"],
            size_hint_y=None,
            height=dp(44),
        )
        self.filter_spinner.bind(text=lambda _s, _v: self.refresh())
        root.add_widget(self.filter_spinner)

        self.scroll = ScrollView()
        self.box = GridLayout(cols=1, spacing=dp(4), size_hint_y=None)
        self.box.bind(minimum_height=self.box.setter("height"))
        self.scroll.add_widget(self.box)
        root.add_widget(self.scroll)
        self.add_widget(root)

    def refresh(self) -> None:
        app = App.get_running_app()
        mode = self.filter_spinner.text
        rows: list[tuple[int, str]] = []

        if mode in ("todos", "transfer", "youth_promotion"):
            for item in app.dataset.get("transfer_history", []):
                kind = str(item.get("type", "transfer"))
                if mode != "todos" and kind != mode:
                    continue
                yr = int(item.get("season", 0))
                txt = (
                    f"{yr} · {'Cantera' if kind == 'youth_promotion' else 'Fichaje'}: "
                    f"{item.get('player_name', '')} ({item.get('from_club_name', '—')} -> {item.get('to_club_name', '—')})"
                )
                rows.append((yr, txt))

        if mode in ("todos", "retirement"):
            for item in app.dataset.get("retirement_history", []):
                yr = int(item.get("season", 0))
                rows.append((yr, f"{yr} · Retiro: {item.get('name', '')} ({item.get('club_name', '—')}, {item.get('age', '?')}a)"))

        rows.sort(key=lambda r: -r[0])
        self.box.clear_widgets()
        for _yr, txt in rows:
            self.box.add_widget(Button(text=txt, size_hint_y=None, height=dp(42)))


class DiagnosticsScreen(Screen):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="diagnostics", **kwargs)
        root = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        btns = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(6))
        for label, cb in (
            ("Verificar", self.refresh),
            ("Export JSON", self._export_json),
            ("Export CSV", self._export_csv),
            ("Recargar", self._reload),
        ):
            b = Button(text=label)
            b.bind(on_release=lambda _btn, fn=cb: fn())
            btns.add_widget(b)
        root.add_widget(btns)

        self.report_lbl = Label(text="", halign="left", valign="top")
        self.report_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
        root.add_widget(self.report_lbl)
        self.add_widget(root)

    def _popup(self, title: str, msg: str) -> None:
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        content.add_widget(Label(text=msg))
        close_btn = Button(text="Cerrar", size_hint_y=None, height=dp(40))
        pop = Popup(title=title, content=content, size_hint=(0.85, 0.35))
        close_btn.bind(on_release=pop.dismiss)
        content.add_widget(close_btn)
        pop.open()

    def refresh(self) -> None:
        app = App.get_running_app()
        report = verify_save_integrity(app.save_path, app.dataset)
        self.report_lbl.text = f"Save: {app.save_path}\n\n{report.format_text()}"

    def _export_json(self) -> None:
        app = App.get_running_app()
        out = app.save_path.parent / f"la_gloria_eterna_s{app.current_season}.json"
        try:
            export_summary_json(out, app.dataset, current_season=app.current_season, active_mod_profile="base", save_path=app.save_path)
            self._popup("Exportado JSON", str(out))
        except Exception as exc:
            self._popup("Error al exportar JSON", str(exc))

    def _export_csv(self) -> None:
        app = App.get_running_app()
        out = app.save_path.parent / f"la_gloria_eterna_s{app.current_season}.csv"
        try:
            export_summary_csv(out, app.dataset)
            self._popup("Exportado CSV", str(out))
        except Exception as exc:
            self._popup("Error al exportar CSV", str(exc))

    def _reload(self) -> None:
        app = App.get_running_app()
        loaded_season = load_dataset_gz_merge(app.save_path, app.dataset)
        if loaded_season is not None:
            app.current_season = loaded_season
        app.refresh_all_screens()
        self._popup("Recargado", f"Temporada actual: {app.current_season}")


class LaGloriaEternaApp(App):
    title = APP_TITLE

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.dataset = build_sample_dataset()
        self.assets_root = BASE_DIR / "assets"
        self.save_path: Path = BASE_DIR / "saves" / "la_gloria_eterna.json.gz"
        self.current_season = 2026
        self.rng = random.Random(2026)
        self.sim_log: list[str] = []

    def _resolve_storage_dir(self) -> Path:
        if platform == "android":
            return Path(self.user_data_dir)
        return BASE_DIR / "saves"

    def build(self) -> BoxLayout:
        if platform not in ("android", "ios"):
            Window.size = (412, 860)

        storage_dir = self._resolve_storage_dir()
        storage_dir.mkdir(parents=True, exist_ok=True)
        self.save_path = storage_dir / "la_gloria_eterna.json.gz"

        loaded_season = load_dataset_gz_merge(self.save_path, self.dataset)
        if loaded_season is not None:
            self.current_season = loaded_season

        root = BoxLayout(orientation="vertical")

        self.top_bar = Label(
            text=f"{APP_TITLE} · Temporada {self.current_season}",
            size_hint_y=None,
            height=dp(44),
        )
        root.add_widget(self.top_bar)

        self.sm = ScreenManager(transition=SlideTransition(duration=0.15))
        for screen in (
            CompetitionScreen(),
            PalmaresScreen(),
            AwardsScreen(),
            MarketScreen(),
            DiagnosticsScreen(),
        ):
            self.sm.add_widget(screen)
        root.add_widget(self.sm)

        nav = BoxLayout(size_hint_y=None, height=dp(56))
        for label, screen_name in (
            ("Comp.", "competition"),
            ("Palmarés", "palmares"),
            ("Premios", "awards"),
            ("Mercado", "market"),
            ("Diagn.", "diagnostics"),
        ):
            btn = Button(text=label)
            btn.bind(on_release=lambda _b, name=screen_name: self._switch_tab(name))
            nav.add_widget(btn)
        root.add_widget(nav)

        Clock.schedule_once(lambda _dt: self.refresh_all_screens(), 0)
        return root

    def _switch_tab(self, name: str) -> None:
        self.sm.current = name
        screen = self.sm.get_screen(name)
        if hasattr(screen, "refresh"):
            screen.refresh()

    def simulate_next_season(self) -> None:
        season = self.current_season
        summary = simulate_full_season(self.dataset, season, self.rng)
        lifecycle = run_squad_lifecycle(self.dataset, season, self.rng)

        self.sim_log.extend(summary.lines)
        self.sim_log.extend(lifecycle.lines)

        self.current_season += 1
        save_dataset_gz(self.save_path, self.dataset, self.current_season)
        self.refresh_all_screens()

    def refresh_all_screens(self) -> None:
        self.top_bar.text = f"{APP_TITLE} · Temporada {self.current_season}"
        for name in ("competition", "palmares", "awards", "market", "diagnostics"):
            screen = self.sm.get_screen(name)
            if hasattr(screen, "refresh"):
                screen.refresh()


if __name__ == "__main__":
    LaGloriaEternaApp().run()
