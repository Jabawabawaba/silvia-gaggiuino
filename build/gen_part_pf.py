"""Drawing for the Silvia's pump thermal fuse part guide. Same conventions as gen_part_svgs.py: every moving piece
carries data-k and part-guides-data.js moves them step by step. A diagram, not from a photo: where the fuse sits on
the pump and how it's held vary by Silvia, and some have none.

python3 gen_part_pf.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def g(key, inner):
    return f'<g data-k="{key}">{inner}</g>'


def t(x, y, s, cls="cap", anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text class="{cls}" x="{x}" y="{y}"{a}>{s}</text>'


def main():
    s = ['<svg id="pg-pf" viewBox="0 0 480 330" role="img" aria-labelledby="pg-pf-t"><title id="pg-pf-t">The Silvia\'s pump thermal fuse: a small '
         'protector on the pump\'s coil, between one pump terminal and the neutral wires AC10 and AC11. AC14 from J12 is on the pump\'s other '
         'terminal. A diagram, not from a photo.</title>']
    s.append('<rect class="brass" x="34" y="156" width="70" height="58" rx="6"/><rect class="brass" x="14" y="176" width="22" height="18" rx="3"/>')
    s.append('<rect class="pumpb" x="104" y="132" width="150" height="106" rx="8"/>' + t(179, 190, "pump coil", "lbl", "middle"))
    s.append(t(69, 232, "pump", "cap", "middle"))
    s.append('<rect class="spade" x="254" y="150" width="20" height="10" rx="1"/><rect class="spade" x="254" y="208" width="20" height="10" rx="1"/>')
    # AC14 on the pump's other terminal
    s.append('<path class="wire-m" d="M286,213 H350 C372,213 372,262 394,262 H466"/><rect class="isl" x="256" y="205" width="30" height="16" rx="3"/>')
    s.append(t(330, 236, "AC14", "lbl") + t(466, 282, "from J12 on the PCB", "cap", "end"))
    # the fuse: on the coil, one side to a pump terminal, the other a free terminal
    s.append('<path class="wire-g" d="M186,124 H300 C316,124 316,155 300,155 H274"/><path class="wire-g" d="M150,124 C128,124 128,92 150,92 H300"/>')
    s.append('<rect class="spade" x="298" y="87" width="22" height="10" rx="1"/>')
    s.append('<ellipse class="paste" cx="168" cy="131" rx="24" ry="5"/><rect class="steelc" x="150" y="118" width="36" height="12" rx="4"/>'
             '<rect class="ptfe" x="155" y="117" width="26" height="14" rx="3"/>')
    s.append(t(98, 114, "pump fuse", "lbl", "end") + t(309, 80, "its terminal", "cap", "middle"))
    s.append(g("ring", '<circle class="magring" cx="168" cy="124" r="30"/>'))
    s.append(g("stay", '<rect class="tagb" x="14" y="44" width="150" height="40" rx="4"/>' + t(89, 61, "stays where it is,", "tagt", "middle")
               + t(89, 76, "in the pump's neutral", "tagt", "middle")))
    # the doubled spade with AC10 and AC11
    s.append(g("cb", '<path class="wire-g" d="M352,88 C388,88 398,62 466,62"/><path class="wire-g" d="M352,96 C388,96 398,122 466,122"/>'
               '<rect class="isl-b" x="320" y="84" width="34" height="16" rx="3"/>'
               + t(466, 50, "AC10, from the lamp", "cap", "end") + t(466, 142, "AC11, to the solenoid", "cap", "end")))
    s.append(g("cbT", t(212, 66, "one blue spade,", "cap", "middle") + t(212, 79, "two wires", "cap", "middle")))
    s.append(g("tie", '<path class="tie" d="M400,72 V112"/>'))
    s.append(g("ok", '<circle class="okc" cx="436" cy="200" r="16"/><path class="okt" d="M428,200 l6,6 l10,-12"/>'))
    s.append(g("opn", '<rect class="tagb" x="20" y="256" width="150" height="40" rx="4"/>' + t(95, 273, "reads open: replace it,", "tagt", "middle")
               + t(95, 288, "never bridge it", "tagt", "middle")))
    s.append(t(190, 304, "A diagram, not from a photo: where the fuse sits") + t(190, 319, "and how it's held vary by Silvia."))
    s.append('</svg>')
    open(os.path.join(HERE, "part-pf.svg.html"), "w").write("".join(s) + "\n")


if __name__ == "__main__":
    main()
