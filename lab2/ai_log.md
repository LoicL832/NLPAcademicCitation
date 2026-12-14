# AI usage log

One row per use. This becomes the appendix of the report. The last two columns are for us to fill in or confirm.

| # | Tool / model | Prompt | What was kept | Verification: what and how | Why an LLM, and why it was the right tool |
|---|---|---|---|---|---|
| 1 | Claude Code (Claude Opus 5.5) | "make a folder for lab1, stick all of the stuff into it, make a folder for lab 2, move the lab2 pdf there, then lets plan lab2" | Folder layout, work plan, and the idea of windows that cross paragraphs with a 1-sentence overlap | TODO | TODO |
| 2 | Claude Code (Claude Opus 5.5) | "set up the lab 2 notebook with overlapping windows, then commit and push it" | Part 0 code and text (including removing `[26]` and `[32]`), annotation templates, format checker. No rules, relations, annotations or hypotheses were generated | TODO | TODO |
| 3 | Claude Code (Claude Opus 5.5) | "for the work i need to do, walk me through it in socractic question and suggestion format" | Our answers to its questions became the annotation rules. It worded them, and its counter-examples made us change two: splitting names at "at" and commas, and counting the people of paragraph 9 as doctoral students | TODO | TODO |
| 4 | Claude Code (Claude Opus 5.5) | "draft me a rough list, with 2-3 contention points total" | 10 of the 12 candidate relations, which came from the TD's examples, our own rules and paragraphs outside the gold set. No triplets for paragraphs 1 and 3 were generated | TODO | TODO |
| 5 | Claude Code (Claude Opus 5.5) | "what relation do you recommend we cut and why" | Both recommendations: removing `workedWith`, and always writing `hasRole` and `worksAt` together | TODO | TODO |
| 6 | Claude Code (Claude Opus 5.5) | Rough annotations of paragraphs 1 and 3 by annotator A, with "clean this up" | Conversion to JSON, the list of pronoun and date mentions, and a DBpedia lookup of each name. A chose the page or NIL for the ambiguous ones, except the Vector Institute page, which the tool found. It pointed out unused relations and gaps. A asked for `bornOn`, `doctoralAdvisor`, `awardReceived` and `partOf`, and the tool filled in those triplets (5 of 18) from the text | TODO | TODO |
