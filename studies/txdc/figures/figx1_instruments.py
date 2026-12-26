"""Fig. X1: who controls which megawatts, under which instrument.

Rows are the encoded instruments (`specs/instruments/*.yaml`), columns the resources of a
colocation campus grouped by controlling party. A filled marker means the resource can supply
the instrument's metered response; the right-hand text gives trigger class and compensation.
"""

from __future__ import annotations

from pathlib import Path

from common import FULL_WIDTH, OKABE_ITO, ROOT, plt, save

from cpflex.instruments import CONTROLLER, RESOURCES, load_all

PARTY_COLORS = {
    "tenant": OKABE_ITO["orange"],
    "operator": OKABE_ITO["blue"],
    "host generator": OKABE_ITO["green"],
}
RESOURCE_LABELS = {
    "tenant_it": "tenant\nIT",
    "cooling": "cooling",
    "storage": "UPS and\nbattery",
    "backup_engines": "backup\nengines",
    "host_generator": "host\ngenerator",
}
ORDER = [
    "sb6_backup_or_curtail",
    "doe_202c_2026",
    "firm_load_shed_curtailment",
    "colocation_curtailment",
    "lldms_proposed",
    "ercot_12cp_charge",
    "llmbd",
    "wholesale_price",
]
SHORT = {
    "sb6_backup_or_curtail": ("SB 6 backup or curtail", "pre-EEA3 directive", "none"),
    "doe_202c_2026": ("DOE 202(c), Jan 2026", "pre-EEA3 directive", "not specified"),
    "firm_load_shed_curtailment": ("Firm-load-shed curtailment", "EEA3", "none"),
    "colocation_curtailment": ("Co-location curtailment", "arrangement terms", "none"),
    "lldms_proposed": ("LLDMS (proposed)", "procured deployment", "procured"),
    "ercot_12cp_charge": ("12CP charge", "monthly peak price", "avoided charge"),
    "llmbd": ("Minimum billing demand", "annual floor", "none"),
    "wholesale_price": ("Real-time price", "5-min price", "avoided energy"),
}


def main() -> list[Path]:
    inst = {i.id: i for i in load_all(ROOT / "specs/instruments")}
    fig, ax = plt.subplots(figsize=(FULL_WIDTH, 3.0))
    for r, iid in enumerate(ORDER):
        ok = set(inst[iid].eligible_resources)
        for c, res in enumerate(RESOURCES):
            color = PARTY_COLORS[CONTROLLER[res]]
            if res in ok:
                ax.scatter(c, r, s=70, color=color, zorder=3)
            else:
                ax.scatter(c, r, s=70, facecolor="white", edgecolor="#9a9a9a", lw=0.7, zorder=3)
        label, trig, comp = SHORT[iid]
        ax.text(5.0, r, trig, va="center", fontsize=6.5)
        ax.text(7.0, r, comp, va="center", fontsize=6.5)
    ax.set_yticks(range(len(ORDER)), [SHORT[i][0] for i in ORDER])
    ax.set_xticks(range(len(RESOURCES)), [RESOURCE_LABELS[r] for r in RESOURCES], rotation=0)
    ax.text(5.0, -0.9, "trigger", fontsize=6.5, fontweight="bold")
    ax.text(7.0, -0.9, "compensation", fontsize=6.5, fontweight="bold")
    for party, color in PARTY_COLORS.items():
        ax.scatter([], [], s=40, color=color, label=f"controlled by {party}")
    ax.scatter([], [], s=40, facecolor="white", edgecolor="#9a9a9a", label="not eligible")
    ax.legend(loc="upper center", bbox_to_anchor=(0.36, -0.12), ncol=4)
    ax.set_xlim(-0.5, 8.6)
    ax.set_ylim(len(ORDER) - 0.5, -1.3)
    ax.tick_params(axis="x", length=0)
    ax.tick_params(axis="y", length=0)
    for s in ("left", "bottom"):
        ax.spines[s].set_visible(False)
    out: list[Path] = save(fig, ROOT, "figx1_instruments")
    return out


if __name__ == "__main__":
    print(main())
