#let ink = rgb("#181A1F")
#let ink2 = rgb("#4B5563")
#let muted = rgb("#64748B")
#let rule_col = rgb("#E2E5EA")
#let accent = rgb("#1D4ED8")
#let callout_bg = rgb("#F8FAFC")

#set page(
  paper: "a4",
  margin: (top: 22mm, bottom: 22mm, left: 20mm, right: 20mm),
  header: context {
    if counter(page).get().first() > 1 [
      #set text(font: "Helvetica Neue", size: 7.4pt, fill: muted)
      #grid(
        columns: (1fr, 1fr),
        align(left)[Team Adastra  |  Business Analytics Group Project],
        align(right)[Predicting Equity Tail Risk in China A-Shares],
      )
      #v(-3pt)
      #line(length: 100%, stroke: 0.5pt + rule_col)
    ]
  },
  footer: context {
    if counter(page).get().first() > 1 [
      #line(length: 100%, stroke: 0.5pt + rule_col)
      #v(-1pt)
      #set text(font: "Helvetica Neue", size: 7.4pt, fill: muted)
      #grid(
        columns: (1fr, 1fr),
        align(left)[China A-Shares Quantitative Risk Study (2006–2023)],
        align(right)[Page #counter(page).display("1") of #counter(page).final().first()],
      )
    ]
  },
)

#set text(
  font: "Libertinus Serif",
  size: 9.8pt,
  fill: ink,
  lang: "en",
)

#set par(
  justify: true,
  leading: 0.72em,
  spacing: 1.12em,
)

#set list(spacing: 0.72em, indent: 8pt)
#set enum(spacing: 0.72em, indent: 8pt)

#show math.equation.where(block: true): set block(above: 11pt, below: 11pt)

#show heading.where(level: 1): it => {
  v(20pt, weak: true)
  block(breakable: false)[
    #set text(font: "Helvetica Neue", size: 13.5pt, weight: "semibold", fill: ink)
    #it
    #v(2.5pt)
    #line(length: 100%, stroke: 0.75pt + accent)
  ]
  v(7pt)
}

#show heading.where(level: 2): it => {
  v(15pt, weak: true)
  block(breakable: false)[
    #set text(font: "Helvetica Neue", size: 10.8pt, weight: "semibold", fill: ink)
    #it
  ]
  v(5pt)
}

#show heading.where(level: 3): it => {
  v(10pt, weak: true)
  block(breakable: false)[
    #set text(font: "Helvetica Neue", size: 9.6pt, weight: "medium", fill: ink2)
    #it
  ]
  v(3pt)
}

// Airy booktabs table styling (unslop editorial rhythm)
#show table: set text(font: "Helvetica Neue", size: 7.4pt)
#show table: set par(justify: false, leading: 0.50em)
#set table(
  stroke: (_, y) => (
    top: if y == 0 { 1.0pt + ink } else if y == 1 { 0.55pt + ink2 } else { 0.3pt + rule_col },
    bottom: 0.85pt + ink,
  ),
  inset: (x: 4pt, y: 4.5pt),
)
#show table.cell.where(y: 0): set text(weight: "semibold", fill: ink)
#show table: it => {
  show raw: set text(font: "Menlo", size: 6.3pt, fill: ink)
  it
}

// Generous breathing room around figures and captions
#show figure: set block(breakable: false, above: 13pt, below: 13pt)
#show figure.caption: set text(font: "Helvetica Neue", size: 7.8pt, fill: ink2)
#show figure.caption: set par(justify: false, leading: 0.52em)

// Subtle airy code blocks
#show raw.where(block: true): it => block(
  fill: callout_bg,
  stroke: (left: 1.5pt + rule_col, rest: 0.4pt + rule_col),
  inset: (x: 9pt, y: 7pt),
  radius: 2pt,
  width: 100%,
  above: 9pt,
  below: 9pt,
  breakable: false,
)[
  #set text(font: "Menlo", size: 6.5pt, fill: ink)
  #set par(leading: 0.50em)
  #it
]
#show raw.where(block: false): set text(font: "Menlo", size: 8.2pt, fill: ink2)

// Editorial left-rule callout helper
#let key_finding(title, body) = block(
  fill: callout_bg,
  stroke: (left: 2.2pt + accent),
  inset: (left: 13pt, right: 12pt, top: 10pt, bottom: 10pt),
  width: 100%,
  above: 12pt,
  below: 12pt,
  breakable: false,
)[
  #text(font: "Helvetica Neue", size: 8.0pt, weight: "semibold", fill: accent)[#title]
  #v(4pt)
  #set text(size: 8.9pt, fill: ink)
  #set par(leading: 0.62em)
  #body
]
