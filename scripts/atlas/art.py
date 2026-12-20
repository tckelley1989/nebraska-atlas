"""Section illustrations: flat barn-quilt shapes in slate, tan and ink.

They are decoration, never data, so they use no terracotta or rust: on the Ledger, that color means a shortfall.
"""

INK, SLATE, TAN, PAPER, GOLD = "#1f1d1b", "#344e73", "#c9a66b", "#f7f4ee", "#e3c48f"

_ART = {
    "revenue": ("#e9dfcc", "Coins dropping into a quilt block",
                f'<g transform="translate(110 70)"><rect width="100" height="100" fill="{SLATE}"/><path d="M0 0L50 50L0 100Z" fill="{TAN}"/>'
                f'<path d="M100 0L50 50L100 100Z" fill="{INK}"/><path d="M0 100L50 50L100 100Z" fill="{PAPER}"/></g>'
                f'<circle cx="160" cy="24" r="12" fill="{INK}"/><circle cx="160" cy="24" r="6" fill="{TAN}"/>'
                f'<circle cx="124" cy="44" r="10" fill="{INK}"/><circle cx="124" cy="44" r="5" fill="{TAN}"/>'
                f'<circle cx="198" cy="40" r="10" fill="{INK}"/><circle cx="198" cy="40" r="5" fill="{TAN}"/>'),
    "spending": ("#dde2e6", "Buildings around the Capitol tower",
                 f'<rect x="40" y="110" width="44" height="70" fill="{SLATE}"/><rect x="96" y="90" width="44" height="90" fill="{INK}"/>'
                 f'<rect x="144" y="40" width="32" height="140" fill="{TAN}"/><path d="M144 40Q160 16 176 40Z" fill="{INK}"/>'
                 f'<rect x="180" y="100" width="44" height="80" fill="{INK}"/><rect x="236" y="120" width="44" height="60" fill="{SLATE}"/>'
                 f'<rect x="0" y="180" width="320" height="20" fill="{INK}"/>'),
    "transfers": ("#ece6da", "Money moving between two blocks",
                  f'<rect x="40" y="60" width="80" height="80" fill="{INK}"/><path d="M40 60L80 100L40 140Z" fill="{TAN}"/>'
                  f'<rect x="200" y="60" width="80" height="80" fill="{SLATE}"/><path d="M280 60L240 100L280 140Z" fill="{PAPER}"/>'
                  f'<path d="M132 88H180V76L198 100L180 124V112H132Z" fill="{INK}"/>'),
    "session": (SLATE, "The Nebraska State Capitol tower",
                f'<rect x="0" y="170" width="320" height="30" fill="{INK}"/><rect x="90" y="130" width="140" height="40" fill="{TAN}"/>'
                f'<rect x="138" y="56" width="44" height="74" fill="{TAN}"/><rect x="146" y="66" width="8" height="54" fill="{SLATE}"/>'
                f'<rect x="166" y="66" width="8" height="54" fill="{SLATE}"/><path d="M138 56Q160 22 182 56Z" fill="{GOLD}"/>'
                f'<rect x="158" y="12" width="4" height="16" fill="{GOLD}"/><path d="M0 0L60 0L0 60Z" fill="#2b4061"/>'
                f'<path d="M320 0L260 0L320 60Z" fill="#2b4061"/>'),
    "budget": ("#e9dfcc", "A ledger page",
               f'<rect x="96" y="30" width="128" height="150" fill="{PAPER}"/><rect x="96" y="30" width="128" height="22" fill="{INK}"/>'
               f'<rect x="112" y="70" width="60" height="6" fill="{SLATE}"/><rect x="184" y="70" width="26" height="6" fill="{INK}"/>'
               f'<rect x="112" y="92" width="52" height="6" fill="{SLATE}"/><rect x="184" y="92" width="26" height="6" fill="{INK}"/>'
               f'<rect x="112" y="114" width="64" height="6" fill="{SLATE}"/><rect x="184" y="114" width="26" height="6" fill="{INK}"/>'
               f'<rect x="112" y="136" width="98" height="3" fill="{INK}"/><rect x="112" y="152" width="40" height="8" fill="{TAN}"/>'
               f'<rect x="176" y="150" width="34" height="10" fill="{INK}"/>'),
}


def svg(name: str) -> str:
    bg, label, inner = _ART[name]
    return (f'<svg class="art" viewBox="0 0 320 200" role="img" aria-label="{label}"><rect width="320" height="200" fill="{bg}"/>'
            f'{inner}</svg>')
