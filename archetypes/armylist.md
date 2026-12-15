---
title: "{{ .File.ContentBaseName }}"
date: {{ .Date }}
draft: true
weight: {{ with findRE `^\d+` .File.ContentBaseName }}{{ index . 0 }}{{ else }}0{{ end }}
newrecruit: ""
showPrint: false
showDate: false
showReadingTime: false
showWordCount: false
---

Detachment, force disposition, warlord, secondaries. Tactics notes. Shown on the page, not printed.

{{"{{<"}} armylist {{">}}"}}
