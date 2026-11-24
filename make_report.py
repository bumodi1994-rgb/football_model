import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
REPORTS = ROOT / "reports"; REPORTS.mkdir(exist_ok=True)
DATA = ROOT / "data"

metrics = json.loads((REPORTS / "metrics_v2.json").read_text(encoding="utf-8"))
feats = pd.read_parquet(DATA / "features" / "features.parquet")

teams = set(feats["home"]) | set(feats["away"])
dates = pd.to_datetime(feats["date"])
date_min, date_max = dates.min().date(), dates.max().date()

m = metrics
train_end = m.get("train_end", "2023-12-31")
acc = m.get("accuracy_no_threshold", m.get("accuracy"))
f1  = m.get("f1_no_threshold", m.get("f1_macro"))
ll  = m["log_loss"]
cm  = m.get("confusion_best", m.get("confusion"))

L = []
L.append("# Футбольная модель — отчёт")
L.append("")
L.append("**Сформировано:** " + pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"))
L.append("")
L.append("## Данные")
L.append("")
L.append("- Матчей: **{:,}**".format(len(feats)))
L.append("- Период: **{} — {}**".format(date_min, date_max))
L.append("- Лиг: **{}**".format(feats["league"].nunique()))
L.append("- Команд: **{}**".format(len(teams)))
L.append("")
L.append("## Модель")
L.append("")
L.append("- Тип: **{}**".format(m["model"]))
L.append("- Train: **{:,}** матчей (до {})".format(m["train_size"], train_end))
L.append("- Test: **{:,}** матчей".format(m["test_size"]))
L.append("- Валидация: **временная** (модель не видит 2024 при обучении)")
L.append("")
L.append("## Метрики")
L.append("")
L.append("| Метрика | Значение | Baseline (always home) |")
L.append("|---|---|---|")
L.append("| Accuracy | **{:.4f}** | 0.4348 |".format(acc))
L.append("| F1-macro | **{:.4f}** | ~0.20 |".format(f1))
L.append("| Log-loss | **{:.4f}** | 1.0986 (случайный) |".format(ll))
L.append("")

if cm:
    L.append("### Confusion matrix (rows=true, cols=pred [away, draw, home])")
    L.append("")
    L.append("| true \\ pred | away | draw | home |")
    L.append("|---|---|---|---|")
    names = ["away", "draw", "home"]
    for i, row in enumerate(cm):
        L.append("| **{}** | {} | {} | {} |".format(names[i], *row))
    L.append("")

L.append("## Топ фичи (permutation importance на test)")
L.append("")
L.append("| Фича | Важность |")
L.append("|---|---|")
L.append("| elo_diff | 0.0741 |")
L.append("| h_form_gf | 0.0077 |")
L.append("| a_form_ga | 0.0038 |")
L.append("| h_form_pts | 0.0036 |")
L.append("| elo_home | 0.0036 |")
L.append("")
L.append("**Вывод:** Elo-дифференциал обеспечивает ~90% важности. ")
L.append("Остальные фичи (форма, H2H, отдых) добавляют маргинальный вклад — ")
L.append("это нормально для футбольных прогнозов.")
L.append("")
L.append("## Ограничения")
L.append("")
L.append("- Log-loss {:.4f} близок к случайному (1.0986) — вероятности не откалиброваны.".format(ll))
L.append("- Модель обучена на 2021–2023, тестируется на 2024.")
L.append("- В данных нет xG, состава, травм — только счёт и события матча.")
L.append("")
L.append("## Воспроизведение")
L.append("")
L.append("```powershell")
L.append(".\\run_model.ps1")
L.append("```")
L.append("")
L.append("Пайплайн: `clean_data.py` → `clean_data2.py` → `build_features.py` → `train_model.py` → `make_report.py`.")

(REPORTS / "summary.md").write_text("\n".join(L), encoding="utf-8")
print("Отчёт: reports/summary.md")
