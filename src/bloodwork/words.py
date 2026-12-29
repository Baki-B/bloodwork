"""Everything the report says, in English and Turkish."""

from __future__ import annotations

import re

from .meaning import never_zero

UI = {
    "en": {
        "panels": {"table": "Whole table", "columns": "Columns", "answer": "Answer column", "pair": "Training file against test file"},
        "test": "Test",
        "result": "Result",
        "normal": "Normal",
        "flags": {1: "high", 2: "critical"},
        "low": "low",
        "found": "found",
        "question": "question",
        "none": "none",
        "column": "column",
        "columns": "columns",
        "value": "value",
        "values": "values",
        "row": "row",
        "rows": "rows",
        "sample": "Sample",
        "size": "Size",
        "answer": "Answer column",
        "against": "Test file",
        "guessed": "guessed",
        "not_set": "not given",
        "title": "Blood test of a dataset",
        "clean": "Nothing out of the ordinary.",
        "critical_n": "{n} critical",
        "high_n": "{n} out of range",
        "normal_n": "{n} normal",
        "notes": "What to do",
        "scale": "Among public datasets",
        "higher": "higher than {k} of 100 public datasets",
        "lower": "lower than {k} of 100 public datasets",
        "seen": "found in {k} of 100 public datasets",
        "seen_rare": "found in fewer than 1 of 100 public datasets",
        "nothing": "Checked, nothing found:",
        "of100": "{n} of 100",
        "to": "{a} → {b}",
        "same": "under 10 lost*",
        "stands": "none stands out*",
        "copies": "no copies*",
        "harmless": "under 10 lost*",
        "legend": "The dot is this dataset among the public ones: lowest value on the left, highest on the right. The grey part is normal.",
        "legend_text": "Compared with {n} public datasets, {m} of them with a known answer column. Limits marked with * have a reason of their own.",
        "points": "The test model is a small forest of decision trees inside this tool. 0 points is guessing, 100 is always right.",
        "no_answer": "Not tested. Say which column holds the answer: --target NAME",
        "broken": "{n} rows had too many cells and were left out.",
        "sheets": "The file has {n} sheets. Only the first one was looked at.",
        "sheet": "The file has {n} sheets. Only the largest one, “{name}”, was looked at.",
        "footer": "The last {n} lines hold only notes and were left out.",
        "footer_one": "The last line holds only a note and was left out.",
        "skipped": "The first {n} lines do not belong to the table and were left out.",
        "skipped_one": "The first line does not belong to the table and was left out.",
        "row_names": "There is one name less than there are columns: the first column holds the names of the rows.",
        "nameless": "{n} of {m} columns have no name. Is there a title above the table, or do the names take up two lines? Then this report is about a misread table. Tidy the file first.",
        "counted": "Rows are counted from 0, as pandas does.",
        "first_line": "Row 0 is line {k} of the file.",
        "reading": "This file needs to be read like this:",
        "unnamed": "The file has no column names, so they are called column_1, column_2 and so on.",
        "person": "This is a report about data, not about a person.",
        "drawn": "Date",
        "unusable": "Column {c} cannot be tested as an answer: too few rows, one value only, or too many classes.",
        "prose": "The test model cannot read sentences ({c}), so its points may be too low.",
        "lookalikes": "may be look-alikes rather than copies",
        "accepted": "accepted by you",
        "doubts": "worth a look: rows {rows}",
        "strongest": "strongest: {c}",
        "sorted_fine": "sorted, but it does no harm",
        "in_time": "in the order of {c}",
        "without": "without {c}",
        "unread": "it cannot read sentences",
        "script": "Written by bloodwork for {name}. Read it before you run it: every step says what it is for.",
        "training": "When you train and examine a model:",
        "look": "Look at these before deciding:",
        "short": "and {n} more, which the repair script holds",
        "blind": "the test model knows too little to say",
        "dim": "the test model knows too little to see most of them",
        "read": "How the columns were read",
        "a_column": "Column",
        "read_as": "Read as",
        "holds": "Holds",
        "known_when": "Known",
        "before": "before the answer",
        "after": "with the answer or later",
        "rules": "Rules that every row keeps:",
        "from_to": "{a} to {b}",
        "nearly_always": "nearly always {v}",
        "by_notes": "{n} of {m} columns are described in the notes.",
        "teach": "Is something read wrongly? Teach it: --ask writes a question about the columns that any assistant can answer, --notes takes the answer back.",
        "teach_here": 'Is something read wrongly? The button "Teach it the columns" above this report puts it right.',
        "unknown_notes": "The notes speak of columns that this table does not have: {list}.",
    },
    "tr": {
        "panels": {"table": "Tablonun tamamı", "columns": "Sütunlar", "answer": "Cevap sütunu", "pair": "Eğitim dosyası ile sınav dosyası"},
        "test": "Tetkik",
        "result": "Sonuç",
        "normal": "Normal",
        "flags": {1: "yüksek", 2: "kritik"},
        "low": "düşük",
        "found": "var",
        "question": "soru",
        "none": "yok",
        "column": "sütun",
        "columns": "sütun",
        "value": "değer",
        "values": "değer",
        "row": "satır",
        "rows": "satır",
        "sample": "Numune",
        "size": "Boyut",
        "answer": "Cevap sütunu",
        "against": "Sınav dosyası",
        "guessed": "tahmin edildi",
        "not_set": "verilmedi",
        "title": "Veri setinin kan tahlili",
        "clean": "Olağan dışı bir şey yok.",
        "critical_n": "{n} kritik",
        "high_n": "{n} normal dışı",
        "normal_n": "{n} normal",
        "notes": "Ne yapmalı",
        "scale": "Açık veri setleri arasında",
        "higher": "her 100 açık veri setinin {k} tanesinden yüksek",
        "lower": "her 100 açık veri setinin {k} tanesinden düşük",
        "seen": "her 100 açık veri setinin {k} tanesinde var",
        "seen_rare": "100 açık veri setinin birinde bile yok",
        "nothing": "Bakıldı, bulunmadı:",
        "of100": "{n} / 100",
        "to": "{a} → {b}",
        "same": "10'dan az kayıp*",
        "stands": "öne çıkan yok*",
        "copies": "kopya yok*",
        "harmless": "10'dan az kayıp*",
        "legend": "Nokta bu veri setinin açık veri setleri arasındaki yeri: solda en düşük, sağda en yüksek değer. Gri bölge normal.",
        "legend_text": "{n} açık veri setiyle karşılaştırıldı, {m} tanesinin cevap sütunu biliniyor. * işaretli sınırların kendi gerekçesi var.",
        "points": "Deneme modeli, bu aracın içindeki küçük bir karar ağacı ormanı. 0 puan rastgele tahmin, 100 puan hep doğru demek.",
        "no_answer": "Bakılmadı. Cevabın hangi sütunda olduğunu yaz: --target SÜTUN",
        "broken": "{n} satırda fazladan hücre vardı, dışarıda bırakıldı.",
        "sheets": "Dosyada {n} sayfa var. Yalnızca ilkine bakıldı.",
        "sheet": "Dosyada {n} sayfa var. Yalnızca en büyüğüne, “{name}” sayfasına bakıldı.",
        "footer": "Son {n} satırda yalnızca not var, dışarıda bırakıldı.",
        "footer_one": "Son satırda yalnızca not var, dışarıda bırakıldı.",
        "skipped": "İlk {n} satır tabloya ait değil, dışarıda bırakıldı.",
        "skipped_one": "İlk satır tabloya ait değil, dışarıda bırakıldı.",
        "row_names": "Sütun sayısından bir eksik ad var: ilk sütunda satırların adları duruyor.",
        "nameless": "{m} sütunun {n} tanesinin adı yok. Tablonun üstünde bir başlık mı var, yoksa adlar iki satıra mı yayılmış? Öyleyse bu rapor yanlış okunmuş bir tabloyu anlatıyor. Önce dosyayı düzenle.",
        "counted": "Satırlar pandas'taki gibi 0'dan sayılır.",
        "first_line": "0. satır, dosyanın {k}. satırıdır.",
        "reading": "Bu dosya şöyle okunmalı:",
        "unnamed": "Dosyada sütun adı yok, bu yüzden adları column_1, column_2 diye gidiyor.",
        "person": "Bu rapor bir insanla değil, bir veri setiyle ilgilidir.",
        "drawn": "Tarih",
        "unusable": "{c} sütunu cevap olarak incelenemedi: satır az, tek değer var ya da sınıf sayısı çok fazla.",
        "prose": "Deneme modeli cümleleri okuyamaz ({c}), bu yüzden puanı olduğundan düşük çıkabilir.",
        "lookalikes": "kopya değil, birbirine benzeyen satırlar olabilir",
        "accepted": "senin onayınla geçildi",
        "doubts": "bakmaya değer satırlar: {rows}",
        "strongest": "en güçlüsü: {c}",
        "sorted_fine": "sıralı, ama zararı yok",
        "in_time": "{c} sırasında",
        "without": "{c} olmadan",
        "unread": "cümleleri okuyamaz",
        "script": "{name} için bloodwork yazdı. Çalıştırmadan önce oku: her adımın ne işe yaradığı üstünde yazıyor.",
        "training": "Model eğitip sınarken:",
        "look": "Karar vermeden önce bunlara bak:",
        "short": "ve {n} tane daha, hepsi onarım kodu dosyasında",
        "blind": "deneme modeli bunu söyleyecek kadar bilmiyor",
        "dim": "deneme modelinin bilgisi bunların çoğunu görmeye yetmez",
        "read": "Sütunlar nasıl anlaşıldı",
        "a_column": "Sütun",
        "read_as": "Anlamı",
        "holds": "İçinde",
        "known_when": "Ne zaman biliniyor",
        "before": "cevaptan önce",
        "after": "cevapla birlikte ya da sonra",
        "rules": "Her satırın uyduğu kurallar:",
        "from_to": "{a} ile {b} arası",
        "nearly_always": "neredeyse hep {v}",
        "by_notes": "{m} sütunun {n} tanesi notlarda anlatılmış.",
        "teach": "Yanlış anlaşılan bir şey mi var? Öğret: --ask, sütunlar hakkında herhangi bir yapay zekâ asistanının cevaplayabileceği bir soru yazar, --notes o cevabı geri alır.",
        "teach_here": 'Yanlış anlaşılan bir şey mi var? Raporun üstündeki "Sütunların anlamını öğret" düğmesiyle düzelt.',
        "unknown_notes": "Notlarda bu tabloda olmayan sütunlar geçiyor: {list}.",
    },
}

NAMES = {
    "en": {
        "empty_cells": "Empty cells",
        "emptiest_column": "Emptiest column",
        "disguised_blanks": "Disguised blanks",
        "zero_blanks": "Suspicious zeros",
        "duplicate_rows": "Repeated rows",
        "constant_columns": "Columns that never change",
        "twin_columns": "Twin columns",
        "mixed_columns": "Numbers mixed with text",
        "codes_as_numbers": "Codes read as numbers",
        "date_trouble": "Muddled dates",
        "spelling_variants": "One word, many spellings",
        "broken_letters": "Broken letters",
        "untidy_names": "Untidy column names",
        "impossible_values": "Impossible values",
        "broken_rules": "Rows that break a rule",
        "stray_values": "Stray values",
        "capped_values": "Values cut off at a limit",
        "personal_data": "E-mails and personal numbers",
        "answer_leak": "Answer leak",
        "formula_leak": "Answer can be calculated",
        "known_too_late": "Known only afterwards",
        "same_group": "Rows that belong together",
        "time_order": "Answer drifts with time",
        "sorted_answers": "Sorted by answer",
        "contradictions": "Contradicting rows",
        "wrong_answers": "Wrong answers",
        "class_balance": "Most common answer",
        "rows_per_column": "Rows per column",
        "unanswered_rows": "Rows without an answer",
        "signal": "Score of a test model",
        "shared_rows": "Test rows seen in training",
        "shared_groups": "Groups in both files",
        "time_overlap": "Training rows from the future",
        "told_apart": "Files that can be told apart",
        "new_categories": "Categories never seen before",
        "drift": "Largest shift",
        "unmatched_columns": "Columns that do not match",
    },
    "tr": {
        "empty_cells": "Boş hücre",
        "emptiest_column": "En boş sütun",
        "disguised_blanks": "Gizli boşluk",
        "zero_blanks": "Şüpheli sıfır",
        "duplicate_rows": "Tekrar eden satır",
        "constant_columns": "Hiç değişmeyen sütun",
        "twin_columns": "İkiz sütun",
        "mixed_columns": "Yazıyla karışık sayı",
        "codes_as_numbers": "Sayı sanılan kod",
        "date_trouble": "Karışık tarih",
        "spelling_variants": "Aynı kelime, farklı yazım",
        "broken_letters": "Bozuk harf",
        "untidy_names": "Düzensiz sütun adı",
        "impossible_values": "Olamayacak değer",
        "broken_rules": "Kuralı bozan satır",
        "stray_values": "Aşırı uç değer",
        "capped_values": "Sınırda kesilmiş değer",
        "personal_data": "E-posta ve kişisel numara",
        "answer_leak": "Cevap sızıntısı",
        "formula_leak": "Hesaplanabilen cevap",
        "known_too_late": "Sonradan bilinen sütun",
        "same_group": "Birbirine bağlı satırlar",
        "time_order": "Zamanla değişen cevap",
        "sorted_answers": "Cevaba göre sıralı",
        "contradictions": "Çelişen satır",
        "wrong_answers": "Yanlış cevap",
        "class_balance": "En sık cevap",
        "rows_per_column": "Sütun başına satır",
        "unanswered_rows": "Cevabı olmayan satır",
        "signal": "Deneme modelinin puanı",
        "shared_rows": "Eğitimde görülmüş sınav satırı",
        "shared_groups": "İki dosyada da olan gruplar",
        "time_overlap": "Gelecekten gelen eğitim satırı",
        "told_apart": "Dosyaların birbirinden farkı",
        "new_categories": "Hiç görülmemiş kategori",
        "drift": "En büyük kayma",
        "unmatched_columns": "Eşleşmeyen sütun",
    },
}

SAY = {
    "en": {
        "empty_cells": "{pct} of all cells are blank.",
        "blank_rows": "{k} rows are completely blank.",
        "header": "{k} rows hold the names of the columns once more. Were several files put together?",
        "shifted": "{k} rows are shifted, such as row {i}: from {c} on, the cells belong {by} further {way}. The other tests see these rows put right.",
        "short": "{k} rows end early, such as row {i}: {a} cells instead of {b}. If the missing one is not the last, its values stand under the wrong names.",
        "by": ["one column", "two columns", "three columns"],
        "way": ["left", "right"],
        "blank": "{c} is {p} blank",
        "disguised_blanks": "{list}. To pandas these are ordinary values, not blanks.",
        "polluted": "In a number column they go into every average.",
        "or_more": "In {c}, {v} may also mean “as much or more”.",
        "times": "{v} in {c} ({k}×)",
        "zero_blanks": "{list}. Were these measured, or left out?",
        "never_zero": "{list}. A 0 is not possible there: it probably stands for “not measured”.",
        "zeros": "{c} is 0 in {k} rows, the next value is {v}",
        "duplicate_rows": "{rows} rows are a copy of another row. Coincidence does not explain that many.",
        "besides": "(Not counting {list}.)",
        "copies_exam": "A test model scores {met} of 100 when copies land on both sides of the exam, and {new} when they do not.",
        "constant_columns": "{list}: the same value in every row.",
        "twin_columns": "{list}. Each pair says {same}.",
        "twin_groups": "{list}. Each group says {same}.",
        "twin_pair": "{list}. The two say {same}.",
        "twin_group": "{list}. All of them say {same}.",
        "same": ("nearly the same thing", "the same thing, or nearly", "the same thing"),
        "strangers": "{c} has {v} between the numbers",
        "written": "{c} is stored as text, such as {v}",
        "units": "{c} mixes units: {v}",
        "codes_as_numbers": "{list}.",
        "becomes": "in {c}, {a} becomes {b}",
        "namibia": "in {c}, NA becomes a blank, but among country codes it is Namibia",
        "america": "in {c}, NA becomes a blank, but among codes of continents it is North America",
        "namibia_why": "Pandas takes the letters NA for “not available”, and a piece of the world disappears.",
        "excel": "{c} has {v} among other texts, and Excel makes such dates of 6-25 or SEPT2",
        "excel_why": "What somebody typed was overwritten. Only the first file, or a person who knows it, can bring it back.",
        "impossible": "{c} has {v}, a day that does not exist",
        "order": "in {c} the day comes first in some rows and the month in others",
        "styles": "{c} is written in {n} ways: {v}",
        "century": "{c} has {v}, and pandas takes that for the year {y}",
        "variant": "{a} next to {b}",
        "spaces": "{a} with other spaces in it",
        "typo": "{a} next to {b} (a typing error?)",
        "in": "{c}: {v}",
        "should": "{a} should be {b}",
        "lost": "{a} has lost letters for good",
        "untidy_names": "Hidden spaces in {list}.",
        "cannot": "{c} has {v}, but {what}",
        "times_rows": "({k} rows)",
        "between": "{what} lies between {a} and {b}",
        "not_below": "{what} cannot be below {a}",
        "not_above": "{what} cannot be above {b}",
        "not_negative": "{what} cannot be negative",
        "by_note": "by your notes it",
        "refund": "Or something was sent back or paid back and written down like this, so look at the rows first.",
        "many_out": "That is much of the column, so the notes may speak of another unit.",
        "future": "that day has not come yet",
        "never_after": "{a} is never after {b}",
        "never_above": "{a} is never above {b}",
        "decides": "{a} decides {b}",
        "rule_order": "{rule}, except in {k} of {n} rows. Row {i} has {x} and {y}.",
        "rule_formula": "{rule}, except in {k} of {n} rows. Row {i} says {x}, calculated it is {y}.",
        "rule_decides": "Where {a} is {x}, {b} is {y}, but row {i} says {z}.",
        "in_all": "Such rows: {k} of {n}.",
        "more_rules": "{n} more rules are broken somewhere.",
        "late_notes": "By your notes, {list} is only known together with the answer or later.",
        "late_notes_many": "By your notes, {list} are only known together with the answer or later.",
        "late_why": "What comes with the answer cannot help to predict it. Leave it out, or the score says nothing about real use.",
        "late_name": "{list}: this sounds like something that is only known afterwards.",
        "late_name_many": "{list}: these sound like something that is only known afterwards.",
        "stray_high": "{c} goes up to {v}, the next value is {m}",
        "stray_low": "{c} goes down to {v}, the next value is {m}",
        "scale_low": "{k} of {n} values in {c} look like the others divided by {f}. Are there two units in it?",
        "scale_high": "{k} of {n} values in {c} look like the others multiplied by {f}. Are there two units in it?",
        "sum": "Row {r} is the total of other rows: {c} says {v}.",
        "sum_many": "{k} rows are totals of other rows: {c} says {v}.",
        "mean": "Row {r} is the average of other rows: {c} says {v}.",
        "mean_many": "{k} rows are averages of other rows: {c} says {v}.",
        "sum_why": "Left in, every sum counts twice and every average is wrong.",
        "scale_where": "All of them have {v} in {o}.",
        "scale_why": "An average over two units means nothing, and a model takes the gap for a real difference.",
        "stray_rows": "({k} rows)",
        "cap_top": "{c}: {k} rows have exactly {v}, the highest value",
        "cap_bottom": "{c}: {k} rows have exactly {v}, the lowest value",
        "email": "{c} holds e-mail addresses",
        "card": "{c} holds credit card numbers",
        "iban": "{c} holds bank account numbers",
        "national": "{c} holds national identity numbers",
        "ssn": "{c} is written like US social security numbers",
        "phone": "{c} holds phone numbers",
        "ip": "{c} holds IP addresses",
        "inside": "{c} has an e-mail address in {k} of its texts",
        "leak_one": "{c} alone gives away {pct} of the answer.",
        "leak_all": "{c} alone gives away the whole answer.",
        "leak_more": "{list}: each one gives away the answer almost alone.",
        "leak_filled": "{list}: {only} filled in where the answer is {v}.",
        "only": ["almost only", "only"],
        "leak_along": "{list} changes in the same rows.",
        "leak_along_many": "{list} change in the same rows.",
        "leak_next": "Of the columns that are left, {c} tells the most: {pct} of the answer.",
        "leak_differs": "{list}: the same nearly everywhere, except where the answer is {v}.",
        "leak_empty": "{list}: only blank where the answer is {v}.",
        "leak_only": "{c} is {x} where the answer is {v}, and nowhere else.",
        "leak_blank": "It is only filled in for one of the answers.",
        "with": "A test model scores {a} of 100 with it and {b} without it.",
        "with_many": "A test model scores {a} of 100 with them and {b} without them.",
        "formula": "The answer can be calculated: {v}.",
        "any_of": "The answer is {nearly}{v} as soon as one of these is set: {list}.",
        "nearly": ["nearly always ", ""],
        "together": "{a} and {b} do not know the answer alone, together they do.",
        "same_group": "{c} has {n} different values, each in about {k} rows. A test model scores {a} of 100 on values it has met before and {b} on new ones.",
        "time_order": "The answer changes along {c}. In a shuffled exam a test model scores {a} of 100, asked about later dates it scores {b}.",
        "sorted_answers": "Rows with the same answer stand next to each other. Cut off the last 20% without shuffling, and a test model drops from {a} to {b} of 100.",
        "sorted_number": "Rows next to each other have similar answers. Cut off the last 20% without shuffling, and a test model drops from {a} to {b} of 100.",
        "contradictions": "{rows} rows look like another row but have a different answer. Even a perfect model stops at {p}.",
        "contradictions_number": "Equal rows have different answers. Even a perfect model explains no more than {p} of the differences.",
        "wrong_next": "Row {i}: {a}, the model says {b}.",
        "wrong_answers": "About {pct} of the answers go against the rest of the table, more than unusual rows normally explain. In row {i} the file says {a}. A test model that never saw this row says {b}.",
        "class_balance": "{a} is the answer in {pct} of the rows. A model that always says {a} is right that often, without having learnt anything.",
        "few": "{a} has only {k} rows: too few to learn from and to be examined on.",
        "rows_per_column": "{rows} rows for {columns} columns.",
        "unanswered_rows": "{rows} rows have no answer.",
        "signal": "A test model scores {v} of 100. The columns say almost nothing about the answer.",
        "signal_rest": "Without {list}, a test model scores {v} of 100. The other columns say almost nothing about the answer.",
        "shared_groups": "In {pct} of the test rows, {c} has a value the training file already knows. A test model scores {a} of 100 on known values and {b} on new ones.",
        "time_overlap": "By {c}, {pct} of the training rows are later than the middle of the test file. A test model scores {a} of 100 when it knows later days and {b} when it does not.",
        "told_apart": "A test model tells from which file a row comes and scores {v} of 100. With two alike files it would be guessing.",
        "shared_rows": "{rows} rows of the test file are also in the training file.",
        "new_categories": "{list}: not in the training file.",
        "moved_blank": "{c} is {p} blank in training and {q} blank in the test file",
        "moved_number": "the middle of {c} is {p} in training and {q} in the test file",
        "moved_word": "in {c}, {v} makes up {p} of the training rows and {q} of the test rows",
        "missing": "{c} is missing in the test file",
        "extra": "{c} is only in the test file",
        "type": "{c} is a number in one file and text in the other, such as {v}",
        "more": "and {n} more",
        "about": "about {v}",
    },
    "tr": {
        "empty_cells": "Boş hücrelerin oranı {pct}.",
        "blank_rows": "{k} satır bomboş.",
        "header": "{k} satırda sütun adları yeniden yazılmış. Birkaç dosya mı birleştirildi?",
        "shifted": "Kaymış satır var ({k} tane, ilki {i}. satır): {c} sütunundan başlayarak hücreler {by} {way} olmalı. Öteki testler bunları düzeltilmiş sayar.",
        "short": "Erken biten satır var ({k} tane, ilki {i}. satır): {b} hücre yerine {a}. Eksik olan son hücre değilse değerler yanlış sütunda duruyor.",
        "by": ["bir sütun", "iki sütun", "üç sütun"],
        "way": ["solda", "sağda"],
        "blank": "{c} {p} boş",
        "disguised_blanks": "{list}. Pandas bunları boşluk değil, sıradan değer sanır.",
        "polluted": "Sayı sütununda durdukları için bütün ortalamalara karışıyorlar.",
        "or_more": "{c} içinde {v} “bu kadar ya da daha fazlası” demek de olabilir.",
        "times": "{c} sütununda {v} ({k} kez)",
        "zero_blanks": "{list}. Gerçekten ölçülmüş mü, yoksa boş mu bırakılmış?",
        "never_zero": "{list}. Burada 0 olamaz, büyük ihtimalle “ölçülmedi” demek.",
        "zeros": "{c} {k} satırda 0, sonraki en küçük değer {v}",
        "duplicate_rows": "{rows} satır başka bir satırın kopyası. Tesadüf bu kadarını açıklamıyor.",
        "besides": "({list} sayılmadı.)",
        "copies_exam": "Kopyalar hem eğitime hem sınava düşünce deneme modeli 100 üzerinden {met}, düşmeyince {new} puan alıyor.",
        "constant_columns": "{list}: her satırda aynı değer.",
        "twin_columns": "{list}. Her çift {same} söylüyor.",
        "twin_groups": "{list}. Her grup kendi içinde {same} söylüyor.",
        "twin_pair": "{list}. İkisi {same} söylüyor.",
        "twin_group": "{list}. Hepsi {same} söylüyor.",
        "same": ("neredeyse aynı şeyi", "aynı ya da neredeyse aynı şeyi", "aynı şeyi"),
        "strangers": "{c} sütununda sayıların arasında {v} var",
        "written": "{c} yazı olarak duruyor, örneğin {v}",
        "units": "{c} sütununda farklı birimler karışık: {v}",
        "codes_as_numbers": "{list}.",
        "becomes": "{c} sütununda {a} olan değer {b} oluyor",
        "namibia": "{c} sütununda NA boşluk sayılıyor, oysa ülke kodları arasında Namibya demek",
        "america": "{c} sütununda NA boşluk sayılıyor, oysa kıta kodları arasında Kuzey Amerika demek",
        "namibia_why": "Pandas NA harflerini “veri yok” sanır ve dünyanın bir parçası kaybolur.",
        "excel": "{c} sütununda başka yazıların arasında {v} var; Excel 6-25 ya da SEPT2 gibi yazıları böyle tarihe çevirir",
        "excel_why": "Yazılmış olan şeyin üstüne yazılmış. Onu ancak ilk dosya ya da bilen biri geri getirebilir.",
        "impossible": "{c} sütununda {v} var, böyle bir gün yok",
        "order": "{c} sütununda bazı satırlar günle, bazıları ayla başlıyor",
        "styles": "{c} {n} ayrı biçimde yazılmış: {v}",
        "century": "{c} sütununda {v} var, pandas bunu {y} yılı sanır",
        "variant": "{a} ile {b}",
        "spaces": "{a}, arasındaki boşluk farklı",
        "typo": "{a} ile {b} (yazım hatası mı?)",
        "in": "{c}: {v}",
        "should": "{a} aslında {b}",
        "lost": "{a} harflerini kalıcı olarak kaybetmiş",
        "untidy_names": "Şu adlarda gizli boşluk var: {list}.",
        "cannot": "{c} sütununda {v} var, oysa {what}",
        "times_rows": "({k} satır)",
        "between": "{what} {a} ile {b} arasında olur",
        "not_below": "{what} {a} altında olamaz",
        "not_above": "{what} {b} üstünde olamaz",
        "not_negative": "{what} eksi olamaz",
        "by_note": "notlarına göre bu değer",
        "refund": "Belki de bir iade ya da geri ödeme böyle yazılmıştır, önce satırlara bak.",
        "many_out": "Bu, sütunun önemli bir kısmı; notlar başka bir birimden söz ediyor olabilir.",
        "future": "o gün daha gelmedi",
        "never_after": "{a}, {b} tarihinden sonra olmuyor",
        "never_above": "{a}, {b} değerinden büyük olmuyor",
        "decides": "{a} belliyse {b} de belli",
        "rule_order": "{rule}; {n} satırın {k} tanesi dışında. {i}. satırda {x} ile {y} yazıyor.",
        "rule_formula": "{rule}; {n} satırın {k} tanesinde tutmuyor. {i}. satırda {x} yazıyor, hesaplayınca {y} çıkıyor.",
        "rule_decides": "{a} {x} olunca {b} {y} oluyor, ama {i}. satırda {z} yazıyor.",
        "in_all": "Böyle satır sayısı: {n} satırda {k}.",
        "more_rules": "Bir yerinden bozulan {n} kural daha var.",
        "late_notes": "Notlarına göre {list} ancak cevapla birlikte ya da sonra biliniyor.",
        "late_notes_many": "Notlarına göre {list} ancak cevapla birlikte ya da sonra biliniyor.",
        "late_why": "Cevapla birlikte gelen bir şey, cevabı tahmin etmeye yarayamaz. Çıkar, yoksa puan gerçek kullanım hakkında bir şey söylemez.",
        "late_name": "{list}: adı, ancak cevaptan sonra bilinen bir şeye benziyor.",
        "late_name_many": "{list}: adları, ancak cevaptan sonra bilinen şeylere benziyor.",
        "stray_high": "{c} en çok {v}, bir önceki değer {m}",
        "stray_low": "{c} en az {v}, bir sonraki değer {m}",
        "scale_low": "{c} sütunundaki {n} değerin {k} tanesi, ötekilerin {f} ile bölünmüş hâline benziyor. Tek sütunda iki birim mi var?",
        "scale_high": "{c} sütunundaki {n} değerin {k} tanesi, ötekilerin {f} ile çarpılmış hâline benziyor. Tek sütunda iki birim mi var?",
        "sum": "{r} numaralı satır başka satırların toplamı: {c} sütununda {v} yazıyor.",
        "sum_many": "{k} satır başka satırların toplamı: {c} sütununda {v} yazıyor.",
        "mean": "{r} numaralı satır başka satırların ortalaması: {c} sütununda {v} yazıyor.",
        "mean_many": "{k} satır başka satırların ortalaması: {c} sütununda {v} yazıyor.",
        "sum_why": "Tabloda kalırsa toplamlar iki katına çıkar, ortalamalar yanlış olur.",
        "scale_where": "Hepsinin {o} değeri {v}.",
        "scale_why": "İki birimin ortalaması hiçbir şey anlatmaz, model de farkı hastalıktan ya da indirimden sanır.",
        "stray_rows": "({k} satır)",
        "cap_top": "{c}: {k} satırda tam {v}, yani en yüksek değer",
        "cap_bottom": "{c}: {k} satırda tam {v}, yani en düşük değer",
        "email": "{c} sütununda e-posta adresleri var",
        "card": "{c} sütununda kredi kartı numaraları var",
        "iban": "{c} sütununda banka hesap numaraları var",
        "national": "{c} sütununda kimlik numaraları var",
        "ssn": "{c} ABD sosyal güvenlik numarası biçiminde yazılmış",
        "phone": "{c} sütununda telefon numaraları var",
        "ip": "{c} sütununda IP adresleri var",
        "inside": "{c} sütunundaki {k} metnin içinde e-posta adresi geçiyor",
        "leak_one": "{c} tek başına cevabı {pct} oranında ele veriyor.",
        "leak_all": "{c} tek başına cevabın tamamını ele veriyor.",
        "leak_more": "{list}: her biri cevabı neredeyse tek başına ele veriyor.",
        "leak_filled": "{list}: {only} cevabın {v} olduğu satırlarda dolu.",
        "only": ["neredeyse yalnızca", "yalnızca"],
        "leak_along": "{list} de aynı satırlarda değişiyor.",
        "leak_along_many": "{list} de aynı satırlarda değişiyor.",
        "leak_next": "Kalan sütunlar arasında en çok şeyi {c} söylüyor: cevabın {pct} kadarını.",
        "leak_differs": "{list}: neredeyse her yerde aynı, yalnızca cevabın {v} olduğu satırlarda farklı.",
        "leak_empty": "{list}: yalnızca cevabın {v} olduğu satırlarda boş.",
        "leak_only": "{c}: cevabın {v} olduğu satırlarda {x}, başka hiçbir yerde değil.",
        "leak_blank": "Yalnızca cevaplardan birinde dolu.",
        "with": "Deneme modeli bununla 100 üzerinden {a}, bunsuz {b} puan alıyor.",
        "with_many": "Deneme modeli bunlarla 100 üzerinden {a}, bunlarsız {b} puan alıyor.",
        "formula": "Cevap hesaplanabiliyor: {v}.",
        "any_of": "Şunlardan biri işaretliyse cevap {nearly}{v}: {list}.",
        "nearly": ["neredeyse her zaman ", ""],
        "together": "{a} ve {b} cevabı tek başına bilmiyor, ikisi birlikte biliyor.",
        "same_group": "{c} sütununda {n} farklı değer var, her biri yaklaşık {k} satırda geçiyor. Deneme modeli daha önce gördüğü değerlerde 100 üzerinden {a}, ilk kez gördüklerinde {b} puan alıyor.",
        "time_order": "Cevap {c} boyunca değişiyor. Deneme modeli karıştırılmış sınavda 100 üzerinden {a}, sonraki tarihler sorulunca {b} puan alıyor.",
        "sorted_answers": "Cevabı aynı olan satırlar yan yana duruyor. Karıştırmadan son %20'yi ayırırsan deneme modelinin puanı {a} yerine {b} oluyor.",
        "sorted_number": "Yan yana duran satırların cevapları birbirine yakın. Karıştırmadan son %20'yi ayırırsan deneme modelinin puanı {a} yerine {b} oluyor.",
        "contradictions": "{rows} satır başka bir satırla aynı ama cevabı farklı. Kusursuz bir model bile {p} başarıda kalır.",
        "contradictions_number": "Aynı satırların cevapları farklı. Kusursuz bir model bile farkların en çok {p} kadarını açıklar.",
        "wrong_next": "{i}. satır: {a}, model {b} diyor.",
        "wrong_answers": "Cevapların yaklaşık {pct} kadarı tablonun geri kalanıyla çelişiyor. Sıra dışı satırlar tek başına bu kadarını açıklamaz. {i}. satırda dosya {a} diyor, o satırı hiç görmemiş deneme modeli {b}.",
        "class_balance": "Satırların {pct} kadarında cevap {a}. Hep {a} diyen bir model, hiçbir şey öğrenmeden bu kadar doğru çıkar.",
        "few": "{a} yalnızca {k} satırda var: hem öğrenmeye hem sınamaya yetmez.",
        "rows_per_column": "{columns} sütun için {rows} satır var.",
        "unanswered_rows": "{rows} satırın cevabı yok.",
        "signal": "Deneme modeli 100 üzerinden {v} puan alıyor. Sütunlar cevap hakkında neredeyse hiçbir şey söylemiyor.",
        "signal_rest": "{list} olmadan deneme modeli 100 üzerinden {v} puan alıyor. Öteki sütunlar cevap hakkında neredeyse hiçbir şey söylemiyor.",
        "shared_groups": "Sınav satırlarının {pct} kadarında {c}, eğitim dosyasında da geçen bir değer. Deneme modeli bildiği değerlerde 100 üzerinden {a}, yenilerde {b} puan alıyor.",
        "time_overlap": "{c} sütununa göre eğitim satırlarının {pct} kadarı sınav dosyasının ortasından daha yeni. Deneme modeli sonraki günleri bilince 100 üzerinden {a}, bilmeyince {b} puan alıyor.",
        "told_apart": "Deneme modeli bir satırın hangi dosyadan geldiğini bilmeye çalışınca 100 üzerinden {v} puan alıyor. Dosyalar benzer olsaydı yalnızca tahmin ederdi.",
        "shared_rows": "Sınav dosyasındaki {rows} satır eğitim dosyasında da var.",
        "new_categories": "{list}: eğitim dosyasında hiç geçmiyor.",
        "moved_blank": "{c} eğitimde {p}, sınavda {q} boş",
        "moved_number": "{c} sütununun ortası eğitimde {p}, sınavda {q}",
        "moved_word": "{c} sütununda {v} eğitim satırlarının {p}, sınav satırlarının {q} kadarı",
        "missing": "{c} sınav dosyasında yok",
        "extra": "{c} yalnızca sınav dosyasında var",
        "type": "{c} bir dosyada sayı, diğerinde yazı, örneğin {v}",
        "more": "ve {n} tane daha",
        "about": "yaklaşık {v}",
    },
}

ONE = {  # what English says of a single one. Turkish makes no difference
    "duplicate_rows": "1 row is a copy of another row. Coincidence does not explain that.",
    "more_rules": "1 more rule is broken somewhere.",
    "contradictions": "1 row looks like another row but has a different answer. Even a perfect model stops at {p}.",
    "few": "{a} has only 1 row: too few to learn from and to be examined on.",
    "unanswered_rows": "1 row has no answer.",
    "shared_rows": "1 row of the test file is also in the training file.",
    "broken": "1 row had too many cells and was left out.",
    "blank_rows": "1 row is completely blank.",
    "header": "1 row holds the names of the columns once more. Were several files put together?",
    "short": "Row {i} ends early: {a} cells instead of {b}. If the missing one is not the last, its values stand under the wrong names.",
    "shifted": "Row {i} is shifted: from {c} on, its cells belong {by} further {way}. The other tests see it put right.",
    "doubts": "worth a look: row {rows}",
}


def counted(say, key, n, lang):
    """The sentence for one, or for many."""
    return ONE[key] if lang == "en" and n == 1 else say[key]


WHY = {
    "en": {
        "empty_cells": "Whatever you fill in is your guess, not data.",
        "emptiest_column": "Fill a column that is mostly blank and most of it is made up by you. That it is blank can still be useful, so keep that.",
        "disguised_blanks": "They count as a category of their own or drag the average along.",
        "zero_blanks": "Zeros far below every other value pull the average down.",
        "duplicate_rows": "If a copy lands in both training and test, the exam contains questions the model has already seen.",
        "constant_columns": "A column that never changes cannot explain anything.",
        "twin_columns": "The model hears the same thing twice, and importance is split between the two.",
        "mixed_columns": "Pandas keeps such a column as text: no average, no sorting by size.",
        "codes_as_numbers": "Pandas reads these as numbers and damages them without a word, and afterwards nobody can tell. So the column has to be read as text from the start.",
        "date_trouble": "Pandas guesses, row by row. 03/04 becomes March in one row and April in another.",
        "spelling_variants": "To a computer these are different categories.",
        "broken_letters": "The text was read with the wrong alphabet once and saved like that. Names no longer match anything.",
        "untidy_names": 'df["name"] fails with KeyError, and on the screen the name looks right.',
        "impossible_values": "It is a typing error or a code for something else, and it goes into every average.",
        "broken_rules": "Nobody wrote this rule down, the table keeps it by itself in nearly every row. The few exceptions are typing errors, shifted cells or real special cases. Any of the columns may be the wrong one.",
        "stray_values": "Often a typing error, sometimes the most interesting row in the table. Look before you delete.",
        "capped_values": "Whatever lay beyond the limit was written down as the limit. A model learns that nothing ever goes further.",
        "personal_data": "Whoever gets this file can find out who these people are. Before you share the table, put a number in place of each of them. Names and addresses are not recognised here, look for them yourself.",
        "answer_leak": "Ask yourself: would I know this before the answer is known? If not, drop it: the model looks brilliant now and fails in real use. If yes, it is simply a strong column.",
        "formula_leak": "Parts of a total are known only together with the total. If you have them, you do not need a model.",
        "known_too_late": "Ask yourself: do I know this at the moment of the prediction? If not, leave it out: the model looks good now and has nothing to go by in real use. If yes, say so in the notes and this question goes away.",
        "same_group": "Will the model later meet new ones? Then examine it on new ones, or the score is only a memory test.",
        "time_order": "In real use the model is asked about the future. A shuffled exam lets it peek there.",
        "sorted_answers": "The last part of the file holds answers the model has never seen. Shuffle before you split, unless the order is that of time: then the last part is the honest exam.",
        "contradictions": "The columns do not hold what decides the answer. A better model will not help, another column might.",
        "wrong_answers": "Some of these answers may be wrong, some rows are simply unusual, and only a person can tell. The most doubtful rows come first. A model learns the mistakes along with the rest, and an exam with wrong answers in it marks good models down.",
        "class_balance": "A high accuracy means nothing here. Look at every class on its own.",
        "rows_per_column": "With this few rows, some column will match the answer by pure luck.",
        "unanswered_rows": "There is nothing to learn from them, and they break many libraries.",
        "signal": "A bigger model will not help. What decides the answer is not in this table, or there are too few rows to see it.",
        "shared_rows": "The exam contains questions the model has already seen, so part of the score is memory.",
        "shared_groups": "The exam asks about old acquaintances. If the model will meet new ones in real use, the score promises too much.",
        "time_overlap": "In real use nobody knows the days to come. Learn from the past, examine on the future.",
        "told_apart": "The two files do not hold the same kind of rows, even if no single column shows it. A score from one may not hold for the other.",
        "new_categories": "The model has no idea what to do with them, and some libraries stop with an error.",
        "drift": "What was learnt from one file may not hold for the other.",
        "unmatched_columns": "A model trained on a column the test file does not have will not run. Often such a column was removed because it gives the answer away.",
    },
    "tr": {
        "empty_cells": "Boşluğa ne yazarsan yaz, o veri değil senin tahminin olur.",
        "emptiest_column": "Çoğu boş olan sütunu doldurursan çoğunu sen uydurmuş olursun. Yine de boş olması bir bilgi taşıyabilir, onu sakla.",
        "disguised_blanks": "Ya ayrı bir kategori sayılırlar ya da ortalamayı bozarlar.",
        "zero_blanks": "Diğer bütün değerlerin çok altındaki sıfırlar ortalamayı aşağı çeker.",
        "duplicate_rows": "Kopya hem eğitime hem sınava düşerse model soruyu önceden görmüş olur.",
        "constant_columns": "Hiç değişmeyen sütun hiçbir şeyi açıklayamaz.",
        "twin_columns": "Model aynı şeyi iki kez duyar, sütunun önemi ikiye bölünür.",
        "mixed_columns": "Pandas böyle bir sütunu yazı sayar: ortalaması alınamaz, büyüklüğe göre sıralanamaz.",
        "codes_as_numbers": "Pandas bunları sayı sanıp sessizce bozar, sonradan kimse fark edemez. O yüzden sütun baştan yazı olarak okunmalı.",
        "date_trouble": "Pandas satır satır tahmin eder. 03/04 bir satırda mart, diğerinde nisan olur.",
        "spelling_variants": "Bilgisayar için bunlar ayrı kategoriler.",
        "broken_letters": "Metin bir kez yanlış alfabeyle okunup öyle kaydedilmiş. Bu adlar artık hiçbir şeyle eşleşmez.",
        "untidy_names": 'df["ad"] KeyError verir, oysa ekranda ad doğru görünür.',
        "impossible_values": "Ya yazım hatası ya da başka bir şeyin kodudur ve bütün ortalamalara karışır.",
        "broken_rules": "Bu kuralı kimse yazmadı, tablo neredeyse her satırda kendiliğinden uyuyor. Uymayan birkaç satır ya yazım hatası ya kaymış hücre ya da gerçek bir istisna. Yanlış olan, bu sütunların herhangi biri olabilir.",
        "stray_values": "Çoğu zaman yazım hatasıdır, bazen de tablonun en ilginç satırı. Silmeden önce bak.",
        "capped_values": "Sınırın ötesindeki her şey sınırın kendisi olarak yazılmış. Model hiçbir şeyin daha ileri gitmediğini öğrenir.",
        "personal_data": "Dosyayı eline geçiren herkes bu kişilerin kim olduğunu bulabilir. Tabloyu paylaşmadan önce her birinin yerine bir numara koy. Ad ve adresler burada tanınmaz, onlara kendin bak.",
        "answer_leak": "Kendine sor: cevap belli olmadan önce bunu bilebilir miydim? Hayırsa çıkar: model şimdi harika görünür, gerçek kullanımda çöker. Evetse bu yalnızca güçlü bir sütundur.",
        "formula_leak": "Toplamın parçaları ancak toplamla birlikte bilinir. Parçalar elindeyse modele ihtiyacın yok.",
        "known_too_late": "Kendine sor: tahmin anında bunu biliyor olacak mıyım? Hayırsa çıkar: model şimdi iyi görünür, gerçek kullanımda dayanağı kalmaz. Evetse notlara yaz, bu soru bir daha çıkmaz.",
        "same_group": "Model ileride yenileriyle mi karşılaşacak? O zaman onu yenileriyle sına, yoksa puan yalnızca ezber ölçer.",
        "time_order": "Gerçek kullanımda modele gelecek sorulur. Karıştırılmış sınav, geleceğe göz atmasına izin verir.",
        "sorted_answers": "Dosyanın sonunda modelin hiç görmediği cevaplar kalır. Bölmeden önce karıştır; ama sıra zaman sırasıysa karıştırma, o zaman dürüst sınav son kısımdır.",
        "contradictions": "Cevabı belirleyen şey bu sütunlarda yok. Daha iyi model işe yaramaz, yeni bir sütun yarayabilir.",
        "wrong_answers": "Bu cevapların bir kısmı yanlış olabilir, bir kısmı yalnızca sıra dışı; bunu ancak bir insan ayırt eder. En şüpheliler başta. Model yanlışları da öğrenir, içinde yanlış cevap olan sınav iyi modele düşük not verir.",
        "class_balance": "Yüksek doğruluk oranı burada bir şey ifade etmez. Her sınıfa ayrı ayrı bak.",
        "rows_per_column": "Satır bu kadar azken bir sütun sırf şans eseri cevapla uyuşur.",
        "unanswered_rows": "Bunlardan öğrenilecek bir şey yok, birçok kütüphane de hata verir.",
        "signal": "Daha büyük model işe yaramaz. Cevabı belirleyen şey bu tabloda yok ya da görmeye yetecek kadar satır yok.",
        "shared_rows": "Sınavda modelin önceden gördüğü sorular var, bu yüzden puanın bir kısmı ezber.",
        "shared_groups": "Sınav eski tanıdıkları soruyor. Model gerçek kullanımda yenileriyle karşılaşacaksa bu puan fazla iyimser.",
        "time_overlap": "Gerçek kullanımda sonraki günleri kimse bilmez. Geçmişten öğret, gelecekle sına.",
        "told_apart": "Tek bir sütunda görünmese bile iki dosyada aynı türden satırlar yok. Birinde alınan puan diğerinde geçerli olmayabilir.",
        "new_categories": "Model bunlarla ne yapacağını bilmez, bazı kütüphaneler hata verip durur.",
        "drift": "Bir dosyadan öğrenilen diğerinde geçerli olmayabilir.",
        "unmatched_columns": "Sınav dosyasında olmayan bir sütunla eğitilen model çalışmaz. Böyle bir sütun çoğu zaman cevabı ele verdiği için çıkarılmıştır.",
    },
}


READ = {
    "en": {
        "empty": "nothing, every cell is blank",
        "label": "a label of the row",
        "date": "a date",
        "one": "always the same value",
        "two": "one of two values",
        "number": "a number",
        "code": "a code",
        "category": "one of {n} values",
        "text": "free text",
        "age": "an age in years",
        "percent": "a percentage",
        "probability": "a probability",
        "latitude": "a latitude",
        "longitude": "a longitude",
        "month": "a month",
        "hour": "an hour",
        "year": "a year",
        "humidity": "a humidity",
        "ph": "a pH value",
        "size": "a size or an amount",
        "count": "a count",
        "money": "an amount of money",
        "email": "e-mail addresses",
        "card": "credit card numbers",
        "iban": "bank account numbers",
        "national": "national identity numbers",
        "ssn": "US social security numbers",
        "phone": "phone numbers",
        "ip": "IP addresses",
    },
    "tr": {
        "empty": "hiçbir şey, bütün hücreler boş",
        "label": "satırın etiketi",
        "date": "tarih",
        "one": "hep aynı değer",
        "two": "iki değerden biri",
        "number": "sayı",
        "code": "kod",
        "category": "{n} değerden biri",
        "text": "serbest metin",
        "age": "yaş",
        "percent": "yüzde",
        "probability": "olasılık",
        "latitude": "enlem",
        "longitude": "boylam",
        "month": "ay",
        "hour": "saat",
        "year": "yıl",
        "humidity": "nem",
        "ph": "pH değeri",
        "size": "büyüklük ya da miktar",
        "count": "adet",
        "money": "para tutarı",
        "email": "e-posta adresi",
        "card": "kredi kartı numarası",
        "iban": "banka hesap numarası",
        "national": "kimlik numarası",
        "ssn": "ABD sosyal güvenlik numarası",
        "phone": "telefon numarası",
        "ip": "IP adresi",
    },
}


def pct(x, lang="en"):
    if 0 < x < 0.0005:
        t = "<0.1"
    elif 0.9995 <= x < 1:
        t = ">99.9"
    else:
        t = f"{x * 100:.1f}".removesuffix(".0") if x < 0.1 or x > 0.9 else f"{x * 100:.0f}"
    if lang == "tr":
        return f"%{t.replace('.', ',')}" if t[0] not in "<>" else f"{t[0]}%{t[1:].replace('.', ',')}"
    return t + "%"


def number(n, lang="en"):
    if float(n).is_integer():
        t = f"{int(n):,}" if abs(n) < 1e15 else f"{n:.4g}"
    elif abs(n) >= 1:
        t = f"{n:,.2f}".rstrip("0").rstrip(".")
    else:
        t = f"{n:.3g}"
    return t.translate(str.maketrans(",.", ".,")) if lang == "tr" else t


def value(n, lang="en"):
    """A number from the file. Years and codes keep their look, so no separators below 10,000."""
    return number(n, lang) if abs(n) >= 10_000 or not float(n).is_integer() else f"{int(n)}"


HIDDEN = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def visible(text):
    """Some characters are orders to the screen, such as "clear it" or "write backwards". A file may hold them, so they are spelled out."""
    return HIDDEN.sub(lambda m: f"\\x{ord(m[0]):02x}" if ord(m[0]) < 256 else f"\\u{ord(m[0]):04x}", text)


def _near(a, b, most=36):
    """The part of a long text where something is wrong with it."""
    marks = [a.index(x) for x in ("\ufffd", "ï¿½") if x in a] or [0]
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), 0) if b else min(marks)
    start = max(0, at - 12) if max(len(a), len(b or "")) > most else 0
    word = a.rfind(" ", 0, start) + 1
    start = word if start - word < 10 else start
    return tuple(t and "…" * (start > 0) + t[start:] for t in (a, b))


def _spelled(change, say):
    """Two spellings of one text, and of a long one the part where they differ."""
    a, b = (" ".join(t.split()) for t in change[:2])
    if a == b:
        return say["spaces"].format(a=quote(a))
    a, b = map(quote, _near(a, b))
    return say["typo" if change[2:] else "variant"].format(a=a, b=b)


def quote(v):
    v = str(v)
    v = " ".join(v.split()) if v.strip() == v else v.replace("\t", "\\t").replace("\r", "").replace("\n", "\\n")
    return f"“{v[:40]}…”" if len(v) > 41 else f"“{v}”"


def _some(items, lang, most=3):
    if len(items) > most + 1:
        items = [*items[:most], SAY[lang]["more"].format(n=len(items) - most)]
    return "; ".join(items)


def _capital(text):
    return text[:1].upper() + text[1:] if text[:1].islower() and " " in text and text.split()[0] in ("in", "the") else text


def tell(r, lang, target=None):
    """What was found, in plain sentences."""
    return _tell(r, lang, target).replace("….", "…")


def _tell(r, lang, target):
    d, say, t = r.details, SAY[lang], r.test
    n, p, v, q = (lambda x: number(x, lang)), (lambda x: pct(x, lang)), (lambda x: value(x, lang)), quote
    some = lambda xs: _some(list(xs), lang)
    whole = lambda x: f"{x:.0f}"
    many = "_many" if len(d.get("found") or d.get("asked") or ()) > 1 else ""
    exam = lambda: " " + say["with" + many].format(a=whole(d["with"]), b=whole(d["without"])) if "with" in d else ""
    if t == "emptiest_column":
        return some(say["blank"].format(c=c, p=p(x)) for c, x in d["columns"] if x > r.limit) + "."
    if t == "disguised_blanks":
        return (
            say[t].format(list=some(say["times"].format(c=f[0], v=q(f[1]), k=n(f[2])) for f in d["columns"]))
            + (" " + say["polluted"] if r.level == 2 else "")
            + "".join(" " + say["or_more"].format(c=f[0], v=q(f[5][0])) for f in [f for f in d["columns"] if f[5]][:2])
        )
    if t == "zero_blanks":
        how = "never_zero" if all(never_zero(c) for c, _, _ in d["columns"]) else t
        return _capital(say[how].format(list=some(say["zeros"].format(c=c, k=n(k), v=v(x)) for c, k, x in d["columns"])))
    if t == "duplicate_rows":
        out = counted(say, t, d["rows"], lang).format(rows=n(d["rows"]))
        if d["ignored"]:
            out += " " + say["besides"].format(list=", ".join(d["ignored"][:4]))
        return out + (
            " " + say["copies_exam"].format(met=whole(d["met"]), new=whole(d["new"])) if d.get("met", 0) - d.get("new", 0) >= 3 else ""
        )
    if t == "twin_columns":
        alone, two = len(d["groups"]) == 1, max(map(len, d["groups"])) == 2
        return say["twin_pair" if alone and two else "twin_group" if alone else t if two else "twin_groups"].format(
            list=some((" = " if same else " ≈ ").join(g[:4]) + (" …" if len(g) > 4 else "") for g, same in zip(d["groups"], d["exact"])),
            same=say["same"][2 if all(d["exact"]) else 1 if any(d["exact"]) else 0],
        )
    if t == "empty_cells":
        rows = counted(say, "blank_rows", d["rows"], lang).format(k=n(d["rows"]))
        return " ".join([say[t].format(pct=p(r.value))] * (r.value > r.limit) + [rows] * (d["rows"] > 0))
    if t == "mixed_columns":
        again = [
            counted(say, "shifted", f[3], lang).format(
                k=n(f[3]), i=n(f[2][0]), c=f[0], by=say["by"][abs(f[4]) - 1], way=say["way"][f[4] > 0]
            )
            for f in d["columns"]
            if f[1] == "shifted"
        ]
        again += [
            counted(say, "short", f[3], lang).format(k=n(f[3]), i=n(f[2][0]), a=n(f[4]), b=n(f[5])) for f in d["columns"] if f[1] == "short"
        ]
        again += [counted(say, "header", f[3], lang).format(k=n(f[3])) for f in d["columns"] if f[1] == "header"]
        rest = [
            say[f[1]].format(c=f[0], v=", ".join(q(x) for x in f[2]))
            for f in d["columns"]
            if f[1] not in ("shifted", "short", "header", "number")
        ]
        return " ".join(again + ([_capital(some(rest) + ".")] if rest else []))
    if t == "codes_as_numbers":
        said = (say[kind if kind in ("namibia", "america") else "becomes"].format(c=c, a=a, b=b) for c, a, b, kind in d["columns"])
        return _capital(say[t].format(list=some(said)))
    if t == "date_trouble":
        return _capital(
            some(say[kind].format(c=c, v=", ".join(x) if isinstance(x, list) else q(x), n=len(x), y=y) for c, kind, x, _, y in d["columns"])
            + "."
        )
    if t == "spelling_variants":
        return some(say["in"].format(c=f[0], v=", ".join(_spelled(x, say) for x in f[1][:2])) for f in d["columns"]) + "."
    if t == "broken_letters":
        return (
            some(
                say["in"].format(c=c, v=say["should"].format(a=q(a), b=q(b)) if b else say["lost"].format(a=q(a)))
                for c, a, b in ((f[0], *_near(f[1], f[2])) for f in d["columns"])
            )
            + "."
        )
    if t == "untidy_names":
        return say[t].format(list=some(q(c) for c in d["columns"]))
    if t == "impossible_values":
        return (
            some(
                say["cannot"].format(c=f[0], v=", ".join(f[5][:3]), what=_limits(f[1], f[2], f[3], lang))
                + (" " + say["times_rows"].format(k=n(f[4])) if f[4] > 1 else "")
                for f in d["columns"]
            )
            + "."
            + (" " + say["many_out"] if any(f[7] for f in d["columns"]) else "")
        )
    if t == "broken_rules":
        out = [_broken(x, lang) for x in d["rules"][:3]]
        more = len(d["rules"]) - 3
        return " ".join(out + ([counted(say, "more_rules", more, lang).format(n=more)] if more > 0 else []))
    if t == "known_too_late":
        which = d["found"] or d["asked"]
        return (
            say[("late_notes" if d["found"] else "late_name") + ("_many" if len(which) > 1 else "")].format(list=", ".join(which)) + exam()
        )
    if t == "stray_values":
        out = [
            say["stray_high" if f[2] > f[3] else "stray_low"].format(c=f[0], v=v(f[2]), m=v(f[3]))
            + (" " + say["stray_rows"].format(k=n(f[1])) if f[1] > 1 else "")
            for f in d["columns"]
        ]
        scales = [
            say["scale_low" if f[3] else "scale_high"].format(c=f[0], k=n(f[1]), n=n(f[6]), f=v(float(f"{f[2]:.3g}")))
            + (" " + say["scale_where"].format(o=f[7][0], v=q(f[7][1])) if f[7] else "")
            for f in d["scales"]
        ]
        sums = [say[f[3] + "_many" * (f[2] > 1)].format(r=n(f[4][0]), k=n(f[2]), c=f[0], v=q(f[1])) for f in d["totals"]]
        return " ".join([*sums, *scales, *([some(out) + "."] if out else [])])
    if t == "capped_values":
        return some(say["cap_" + end].format(c=c, v=v(x), k=n(k)) for c, x, k, end in d["columns"]) + "."
    if t == "personal_data":
        return some(say[kind].format(c=c, k=n(k)) for c, kind, k in d["columns"]) + "."
    if t in ("shared_groups", "time_overlap"):
        a, b = (d["met"], d["new"]) if t == "shared_groups" else (d["mixed"], d["later"])
        return say[t].format(pct=p(r.value), c=d["column"], a=whole(a), b=whole(b))
    if t == "answer_leak":
        f, late, names = d["strong"], d["late"], lambda xs: some(xs).replace("; ", ", ").replace(", ve ", " ve ")
        out = [say["leak_all" if r.value >= 0.995 else "leak_one"].format(c=f[0], pct=p(r.value))] if len(f) == 1 else []
        out += [say["leak_more"].format(list=", ".join(f))] if len(f) > 1 else []
        out += [say["leak_blank"]] if d["blank"] else []
        for answer, exact, columns in d["filled"]:
            out.append(say["leak_filled"].format(list=names(columns), v=q(answer), only=say["only"][exact]))
        if d["along"]:
            out.append(say["leak_along" + "_many" * (len(d["along"]) > 1)].format(list=names(d["along"])))
        if late:
            how = "leak_empty" if late["usual"] is None else "leak_only" if late["turned"] else "leak_differs"
            out.append(say[how].format(c=late["same"][0], list=names(late["same"]), v=q(late["class"]), x=q(late["usual"])))
        left = " " + say["leak_next"].format(c=d["next"][0], pct=p(d["next"][1])) if d["next"] else ""
        return " ".join(out) + exam() + left
    if t == "formula_leak":
        if "weights" in d:
            return say["formula"].format(v=formula(d, target, lang)) + exam()
        if d["how"] == "any":
            return (
                say["any_of"].format(
                    v=q(d["answer"]), list=some(d["columns"]).replace("; ", ", ").replace(", ve ", " ve "), nearly=say["nearly"][d["exact"]]
                )
                + exam()
            )
        return say["together"].format(a=d["columns"][0], b=d["columns"][1]) + exam()
    if t == "same_group":
        return say[t].format(
            c=d["column"],
            n=n(d["groups"]),
            k=n(round(d["each"], 1) if d["each"] < 10 else round(d["each"])),
            a=whole(d["met"]),
            b=whole(d["new"]),
        )
    if t == "time_order":
        return say[t].format(c=d["column"], a=whole(d["mixed"]), b=whole(d["later"]))
    if t == "sorted_answers":
        return say["sorted_number" if d["number"] else t].format(a=whole(d["fair"]), b=whole(d["cut"]))
    if t == "contradictions":
        text = say["contradictions_number"] if d["number"] else counted(say, t, d["rows"], lang)
        return text.format(rows=n(d["rows"]), p=p(d["ceiling"]))
    if t == "wrong_answers":
        a, b = d["says"][0]
        first = say[t].format(
            pct=p(r.value),
            i=n(d["at"][0]),
            a=q(a) if isinstance(b, str) else a,
            b=q(b) if isinstance(b, str) else say["about"].format(v=v(b)),
        )
        more = zip(d["at"][1:], d["says"][1:]) if not isinstance(b, str) else ()  # two classes would only take turns
        return " ".join([first, *(say["wrong_next"].format(i=n(i), a=a, b=say["about"].format(v=v(b))) for i, (a, b) in more)])
    if t == "class_balance":
        out = [say[t].format(a=q(d["usual"]), pct=p(r.value))] if r.value >= 0.9 else []
        few = counted(say, "few", d["rows"], lang).format(a=q(d["smallest"]), k=n(d["rows"]))
        return " ".join(out + ([few] if d["rows"] < 10 else []))
    if t in ("signal", "told_apart"):
        without = ", ".join(d["without"][:4]) + (" …" if len(d["without"]) > 4 else "")
        if t == "signal":
            return say["signal_rest" if without else "signal"].format(v=whole(r.value), list=without)
        return say[t].format(v=whole(r.value)) + (" " + say["besides"].format(list=without) if without else "")
    if t == "drift":
        out = []
        for c, x, kind, a, b in d["columns"]:
            if x > 0.1:
                key = {"blank": "moved_blank", "number": "moved_number"}.get(kind, "moved_word")
                out.append(
                    say[key].format(c=c, v=q(kind), p=p(a) if key != "moved_number" else v(a), q=p(b) if key != "moved_number" else v(b))
                )
        return _capital(some(out) + ".")
    if t == "unmatched_columns":
        return some(say[kind].format(c=c, v=q(x)) for c, kind, x in d["columns"]) + "."
    if t == "new_categories":
        return say[t].format(list=some(f"{c}: {q(x)}" for c, x, _ in d["columns"]))
    if t == "constant_columns":
        return say[t].format(list=", ".join(d["columns"][:6]) + (" …" if len(d["columns"]) > 6 else ""))
    if t in ("unanswered_rows", "shared_rows"):
        return counted(say, t, d["rows"], lang).format(rows=n(d["rows"]))
    return say[t].format(pct=p(r.value), rows=n(d["rows"]) if "rows" in d else "", columns=d["columns"] if t == "rows_per_column" else "")


def why(r, lang):
    if r.test == "known_too_late" and r.details["found"]:
        return SAY[lang]["late_why"]
    if r.test == "impossible_values" and any(f[1] in ("count", "money") for f in r.details["columns"]):
        return f"{WHY[lang][r.test]} {SAY[lang]['refund']}"
    if r.test in ("codes_as_numbers", "date_trouble"):  # one kind of trouble has a reason of its own
        kinds = {f[3] if r.test == "codes_as_numbers" else f[1] for f in r.details["columns"]}
        special = kinds & {"namibia", "america", "excel"}
        reasons = [SAY[lang]["excel_why" if "excel" in special else "namibia_why"]] if special else []
        return " ".join([WHY[lang][r.test]] * (len(kinds) > len(special)) + reasons)
    if r.test == "stray_values":
        reasons = {"totals": SAY[lang]["sum_why"], "scales": SAY[lang]["scale_why"], "columns": WHY[lang][r.test]}
        return " ".join(why for kind, why in reasons.items() if r.details[kind])
    return WHY[lang][r.test]


def _limits(kind, low, high, lang):
    """Why a value cannot be: an age lies between 0 and 123, a price cannot be negative."""
    say, f = SAY[lang], lambda x: value(x, lang)
    if kind == "future":
        return say["future"]
    what = say["by_note"] if kind == "notes" else READ[lang][kind]
    if low is not None and high is not None:
        return say["between"].format(what=what, a=f(low), b=f(high))
    return (
        say["not_negative"].format(what=what)
        if low == 0
        else say["not_below"].format(what=what, a=f(low))
        if low is not None
        else say["not_above"].format(what=what, b=f(high))
    )


def rule_text(x, lang):
    """A rule in words or as a formula: start is never after end, bmi = 10,000 × weight / height²."""
    say, c = SAY[lang], x["columns"]
    if x["kind"] == "order":
        return say["never_after" if x["dates"] else "never_above"].format(a=c[0], b=c[1])
    if x["kind"] == "decides":
        return say["decides"].format(a=c[0], b=", ".join(c[1:4]) + (" …" if len(c) > 4 else ""))
    if x["kind"] == "sum":
        return f"{c[0]} = " + " + ".join(c[1:8]) + (" …" if len(c) > 8 else "")
    up = [a + ("²" if p == 2 else "") for a, p in zip(c[1:], x["weights"]) if p > 0]
    down = [a + ("²" if p == -2 else "") for a, p in zip(c[1:], x["weights"]) if p < 0]
    front = [] if abs(x["front"] - 1) < 0.004 else [number(float(f"{x['front']:.3g}"), lang)]
    return f"{c[0]} = " + " × ".join(front + up) + "".join(f" / {a}" for a in down)


def _broken(x, lang):
    say, n, c = SAY[lang], lambda k: number(k, lang), x["columns"]
    if x["kind"] == "decides":
        out = say["rule_decides"].format(
            a=c[0], b=c[1], x=quote(x["says"][0]), y=quote(x["should"]), z=quote(x["says"][1]), i=n(x["at"][0])
        )
        return out + (" " + say["in_all"].format(k=n(x["rows"]), n=n(x["of"])) if x["rows"] > 1 else "")
    text = {"rule": rule_text(x, lang), "k": n(x["rows"]), "n": n(x["of"]), "i": n(x["at"][0]), "x": x["says"][0]}
    if x["kind"] == "order":
        return say["rule_order"].format(**text, y=x["says"][1])
    return say["rule_formula"].format(**text, y=value(float(f"{x['should']:.4g}"), lang))


def formula(d, target, lang="en"):
    """rides = casual + registered, or price = area × rate."""
    if d["logs"]:
        power = [c if abs(w - 1) < 0.02 else f"{c}^{number(round(w, 2), lang)}" for c, w in zip(d["columns"], d["weights"])]
        front = 2.718281828 ** d["rest"]
        return (
            f"{target} = "
            + ("" if abs(front - 1) < 0.02 else number(float(f"{front:.3g}"), lang) + " × ")
            + " × ".join(power[:6])
            + (" …" if len(power) > 6 else "")
        )
    out = ""
    for c, w in list(zip(d["columns"], d["weights"]))[:6]:
        size = "" if abs(abs(w) - 1) < 0.02 else number(float(f"{abs(w):.3g}"), lang) + " × "
        out += (" − " if w < 0 else " + " if out else "") + size + c
    out += " …" if len(d["columns"]) > 6 else ""
    biggest = max(abs(w) for w in d["weights"])
    if abs(d["rest"]) > 0.05 * biggest and abs(d["rest"]) > 0.01:
        out += (" − " if d["rest"] < 0 else " + ") + number(float(f"{abs(d['rest']):.3g}"), lang)
    return f"{target} = {out.strip()}"


def value_text(r, lang):
    """The result and the normal range, the way they stand in the table."""
    ui, d, t = UI[lang], r.details, r.test
    star = "*"
    if t in ("disguised_blanks", "zero_blanks", "new_categories", "unanswered_rows", "wrong_answers"):
        return (pct(r.value, lang) if r.value else ui["none"]), ui["none"]
    if t in ("stray_values", "impossible_values", "broken_rules"):
        k, word = int(r.value), "row" if t == "broken_rules" else "value"
        return (f"{number(k, lang)} {ui[word if k == 1 else word + 's']}" if k else ui["none"]), ui["none"]
    if t == "formula_leak":
        return (ui["found"] if r.value else ui["none"]), ui["none"]
    if t in (
        "constant_columns",
        "twin_columns",
        "mixed_columns",
        "codes_as_numbers",
        "date_trouble",
        "spelling_variants",
        "broken_letters",
        "untidy_names",
        "capped_values",
        "personal_data",
        "unmatched_columns",
        "known_too_late",
    ):
        k = int(r.value)
        return (f"{k} {ui['column' if k == 1 else 'columns']}" if k else ui["none"]), ui["none"]
    if t in ("duplicate_rows", "shared_rows"):
        return (pct(r.value, lang) if r.value else ui["none"]), ui["copies"]
    if t == "answer_leak":
        return pct(r.value, lang), ui["stands"]
    if t in ("same_group", "time_order"):
        a, b = (d["met"], d["new"]) if t == "same_group" else (d.get("mixed"), d.get("later"))
        return (ui["to"].format(a=f"{a:.0f}", b=f"{b:.0f}") if a is not None else ui["none"]), ui["same"]
    if t == "sorted_answers":
        return (ui["to"].format(a=f"{d['fair']:.0f}", b=f"{d['cut']:.0f}") if "cut" in d else ui["none"]), ui["harmless"]
    if t == "rows_per_column":
        return number(round(r.value, 1) if r.value < 10 else round(r.value), lang), f"≥ {number(r.limit, lang)}{star}"
    if t in ("signal", "told_apart"):
        return ui["of100"].format(n=f"{r.value:.0f}"), f"{'≥' if r.low else '≤'} {r.limit:.0f}{star}"
    return pct(r.value, lang), f"≤ {pct(r.limit, lang)}" + ("" if t == "empty_cells" else star)


def remark(r, lang):
    """A word on a normal result that would raise a question."""
    ui, d = UI[lang], r.details
    if r.level:
        return ""
    if r.accepted:
        return ui["accepted"]
    if r.test in ("duplicate_rows", "shared_rows") and r.value:
        return ui["lookalikes"]
    if r.test == "answer_leak":
        return ui["strongest"].format(c=d["columns"][0][0])
    if r.test == "wrong_answers" and d["sees"] != "well":
        return ui["blind" if d["sees"] == "nothing" else "dim"]
    if r.test == "wrong_answers" and d["at"]:
        return counted(ui, "doubts", len(d["at"]), lang).format(rows=", ".join(str(i) for i in d["at"][:4]))
    if r.test == "sorted_answers" and "cut" in d:
        return ui["sorted_fine"]
    if r.test == "sorted_answers" and "along" in d:
        return ui["in_time"].format(c=d["along"])
    if r.test in ("same_group", "time_order"):
        return d["column"]
    if r.test == "signal" and r.value < r.limit:
        return ui["unread"]
    if r.test in ("signal", "told_apart") and d["without"]:
        return ui["without"].format(c=", ".join(d["without"][:2]) + (" …" if len(d["without"]) > 2 else ""))
    return ""
