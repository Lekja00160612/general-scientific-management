// DFG A4 Technical Report & Proposal Typst Template
// Uses chair single-source design tokens (Okabe-Ito #0072B2 primary, Office/AVF-safe sans fonts)

#let project(title: "", authors: (), date: none, body) = {
  set document(title: title)
  set page(
    paper: "a4",
    margin: (x: 25mm, y: 25mm),
    numbering: "1 / 1",
    header: context {
      if counter(page).get().first() > 1 [
        #set text(size: 8.5pt, fill: rgb("#5C6670"))
        #title
        #h(1fr)
        DFG A4 Draft
      ]
    },
  )
  set text(
    font: ("Arial", "Liberation Sans", "Noto Sans", "DejaVu Sans"),
    size: 10.5pt,
    fill: rgb("#1B1F23"),
  )
  set par(justify: true, leading: 0.65em)
  set heading(numbering: "1.1")
  show heading: it => {
    set text(fill: rgb("#0072B2"), weight: "bold")
    v(0.6em)
    it
    v(0.3em)
  }

  if title != "" {
    text(size: 16pt, weight: "bold", fill: rgb("#0072B2"))[#title]
    v(0.3em)
  }
  if authors.len() > 0 {
    text(size: 10pt, fill: rgb("#5C6670"))[#authors.join(", ")]
    v(0.2em)
  }
  if date != none {
    text(size: 9pt, fill: rgb("#5C6670"))[#date]
    v(0.8em)
  }
  line(length: 100%, stroke: 0.6pt + rgb("#0072B2"))
  v(0.8em)

  body
}
