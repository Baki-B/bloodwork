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
        "clean": "Nothing out of the ordinary was found in this table.",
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
        "legend": "The dot shows where this dataset stands among the public ones, with the lowest value on the left and the highest on the right. The grey part is the normal range.",
        "legend_text": "Your table was compared with {n} public datasets, and the answer column is known for {m} of them. Limits marked with * were not counted there but have a reason of their own.",
        "points": "The points come from a test model, a small forest of decision trees inside this tool. 0 points means that it is only guessing, and 100 points means that it is always right.",
        "no_answer": "These tests were not run, because no answer column was given. Say which column holds the answer: --target NAME",
        "broken": "{n} rows had more cells than the table has columns, so they were left out.",
        "sheets": "The file has {n} sheets, and only the first one was looked at.",
        "sheet": "The file has {n} sheets, and only the largest one, “{name}”, was looked at.",
        "footer": "The last {n} lines hold only notes and were left out.",
        "footer_one": "The last line holds only a note and was left out.",
        "skipped": "The first {n} lines do not belong to the table and were left out.",
        "skipped_one": "The first line does not belong to the table and was left out.",
        "row_names": "There is one name less than there are columns, so the first column was taken for the names of the rows.",
        "nameless": "{n} of {m} columns have no name. There may be a title above the table, or the names may take up two lines. If so, this report describes a table that was read wrongly, and you should tidy the file first.",
        "counted": "Rows are counted from 0 here, just as pandas does it.",
        "first_line": "Row 0 is therefore line {k} of the file.",
        "reading": "This file only opens correctly if it is read like this:",
        "unnamed": "The file has no column names, so the columns are called column_1, column_2 and so on.",
        "person": "This report describes a dataset and not a person.",
        "drawn": "Date",
        "unusable": "The column {c} cannot be tested as an answer, because it has too few rows, only one value, or too many different answers.",
        "prose": "The test model cannot read sentences ({c}), so its points may be lower than what is really possible.",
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
        "rules": "These rules were found in the table, and every row keeps them:",
        "from_to": "{a} to {b}",
        "nearly_always": "nearly always {v}",
        "by_notes": "{n} of {m} columns are described in the notes.",
        "teach": "If something was read wrongly here, you can teach it: --ask writes a question about the columns that any AI assistant can answer, and --notes takes the answer back.",
        "teach_here": 'If something was read wrongly here, you can put it right with the button "Teach it the columns" above this report.',
        "unknown_notes": "The notes speak of columns that are not in this table: {list}.",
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
        "clean": "Bu tabloda olağan dışı bir şey bulunmadı.",
        "critical_n": "{n} kritik",
        "high_n": "{n} normal dışı",
        "normal_n": "{n} normal",
        "notes": "Ne yapmalı",
        "scale": "Açık veri setleri arasında",
        "higher": "100 açık veri setinin {k} tanesinden daha yüksek",
        "lower": "100 açık veri setinin {k} tanesinden daha düşük",
        "seen": "100 açık veri setinin {k} tanesinde var",
        "seen_rare": "100 açık veri setinin birinde bile yok",
        "nothing": "Bakıldı, bulunmadı:",
        "of100": "{n} / 100",
        "to": "{a} → {b}",
        "same": "10'dan az kayıp*",
        "stands": "öne çıkan yok*",
        "copies": "kopya yok*",
        "harmless": "10'dan az kayıp*",
        "legend": "Nokta, bu veri setinin açık veri setleri arasındaki yerini gösterir: En düşük değer solda, en yüksek değer sağdadır. Gri bölge normal aralıktır.",
        "legend_text": "Tablon {n} açık veri setiyle karşılaştırıldı; bunların {m} tanesinde cevap sütunu biliniyor. * işaretli sınırlar bu karşılaştırmadan gelmez, her birinin kendi gerekçesi vardır.",
        "points": "Puanları, bu aracın içindeki küçük bir deneme modeli (karar ağaçlarından oluşan bir orman) alıyor. 0 puan yalnızca rastgele tahmin ettiğini, 100 puan ise her zaman doğru bildiğini gösterir.",
        "no_answer": "Cevap sütunu belirtilmediği için bu testler yapılmadı. Cevabın hangi sütunda olduğunu yaz: --target SÜTUN",
        "broken": "{n} satırda sütun sayısından fazla hücre olduğu için bu satırlar incelemeye alınmadı.",
        "sheets": "Dosyada {n} sayfa var ve yalnızca ilki incelendi.",
        "sheet": "Dosyada {n} sayfa var ve yalnızca en büyüğü, “{name}” sayfası incelendi.",
        "footer": "Son {n} satırda yalnızca not bulunduğu için bu satırlar incelemeye alınmadı.",
        "footer_one": "Son satırda yalnızca not bulunduğu için bu satır incelemeye alınmadı.",
        "skipped": "İlk {n} satır tabloya ait olmadığı için incelemeye alınmadı.",
        "skipped_one": "İlk satır tabloya ait olmadığı için incelemeye alınmadı.",
        "row_names": "Sütun sayısından bir eksik ad var, bu yüzden ilk sütunun satır adlarını tuttuğu kabul edildi.",
        "nameless": "{m} sütunun {n} tanesinin adı yok. Tablonun üstünde bir başlık bulunuyor ya da adlar iki satıra yayılıyor olabilir. Öyleyse bu rapor yanlış okunmuş bir tabloyu anlatıyor; önce dosyayı düzenlemen gerekir.",
        "counted": "Burada satırlar, pandas'ta olduğu gibi 0'dan başlayarak sayılır.",
        "first_line": "Yani 0. satır, dosyanın {k}. satırıdır.",
        "reading": "Bu dosya ancak şöyle okunursa doğru açılır:",
        "unnamed": "Dosyada sütun adı olmadığı için sütunlara column_1, column_2 gibi adlar verildi.",
        "person": "Bu rapor bir insanı değil, bir veri setini anlatır.",
        "drawn": "Tarih",
        "unusable": "{c} sütunu cevap olarak incelenemedi, çünkü satır sayısı çok az, sütunda tek bir değer var ya da farklı cevapların sayısı çok fazla.",
        "prose": "Deneme modeli cümleleri okuyamaz ({c}), bu yüzden puanı gerçekte ulaşılabilecek olandan düşük çıkabilir.",
        "lookalikes": "kopya değil, birbirine benzeyen satırlar olabilir",
        "accepted": "senin onayınla geçildi",
        "doubts": "bakmaya değer satırlar: {rows}",
        "strongest": "en güçlüsü: {c}",
        "sorted_fine": "sıralı, ama zararı yok",
        "in_time": "{c} sırasında",
        "without": "{c} olmadan",
        "unread": "cümleleri okuyamaz",
        "script": "Bu dosyayı {name} için bloodwork yazdı. Çalıştırmadan önce oku: Her adımın ne işe yaradığı üstünde yazıyor.",
        "training": "Model eğitip sınarken:",
        "look": "Karar vermeden önce bunlara bak:",
        "short": "ve {n} tane daha, hepsi düzeltme kodunda",
        "blind": "deneme modeli bunu söyleyecek kadar çok şey bilmiyor",
        "dim": "deneme modelinin bilgisi bunların çoğunu görmeye yetmez",
        "read": "Sütunlar nasıl anlaşıldı",
        "a_column": "Sütun",
        "read_as": "Anlamı",
        "holds": "İçinde",
        "known_when": "Ne zaman biliniyor",
        "before": "cevaptan önce",
        "after": "cevapla birlikte ya da sonra",
        "rules": "Şu kurallar tablonun kendisinden çıkarıldı ve bütün satırlar bunlara uyuyor:",
        "from_to": "{a} ile {b} arası",
        "nearly_always": "neredeyse hep {v}",
        "by_notes": "{m} sütunun {n} tanesi notlarda anlatılmış.",
        "teach": "Burada yanlış anlaşılan bir şey varsa bunu öğretebilirsin: --ask, sütunlar hakkında herhangi bir yapay zekâ asistanının cevaplayabileceği bir soru yazar; --notes ise gelen cevabı okur.",
        "teach_here": 'Burada yanlış anlaşılan bir şey varsa raporun üstündeki "Sütunların anlamını öğret" düğmesiyle düzeltebilirsin.',
        "unknown_notes": "Notlarda bu tabloda bulunmayan sütunlar geçiyor: {list}.",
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
        "told_apart": "Birbirinden ayırt edilebilen dosyalar",
        "new_categories": "Hiç görülmemiş kategori",
        "drift": "En büyük kayma",
        "unmatched_columns": "Eşleşmeyen sütun",
    },
}

SAY = {
    "en": {
        "empty_cells": "{pct} of all the cells in this table are blank.",
        "blank_rows": "{k} rows are completely blank and hold no information at all.",
        "header": "{k} rows hold the names of the columns once more. This usually happens when several files were put together into one.",
        "shifted": "{k} rows are shifted, such as row {i}: from the column {c} on, every cell belongs {by} further to the {way}. The other tests already see these rows put right.",
        "short": "{k} rows end early, such as row {i}, which has {a} cells instead of {b}. If the missing cell is not the last one, all the values after it stand under the wrong names.",
        "by": ["one column", "two columns", "three columns"],
        "way": ["left", "right"],
        "blank": "the column {c} is {p} blank",
        "disguised_blanks": "{list}. These look like ways of writing “no value”, but pandas treats them as ordinary values and not as blanks.",
        "polluted": "Because they stand in a column of numbers, they also go into every average.",
        "or_more": "In the column {c}, {v} may also mean “as much or more”, so check that first.",
        "times": "the column {c} contains {v} ({k}×)",
        "zero_blanks": "{list}. Please check whether these zeros were really measured, or whether they stand for values that nobody wrote down.",
        "never_zero": "{list}. A value of 0 is not possible here, so it most likely means that nothing was measured.",
        "zeros": "the column {c} is 0 in {k} rows, while the next smallest value is {v}",
        "duplicate_rows": "{rows} rows are copies of another row, and that is more than coincidence can explain.",
        "besides": "(This comparison does not take into account: {list}.)",
        "copies_exam": "When copies end up both in the training data and in the exam, a test model scores {met} of 100 points. When they are kept apart, it scores {new}.",
        "constant_columns": "Every single row has the same value in {list}.",
        "twin_columns": "{list}. The two columns of each pair say {same}, so one of them is enough.",
        "twin_groups": "{list}. The columns of each group say {same}, so one of them is enough.",
        "twin_pair": "{list}. These two columns say {same}, so one of them is enough.",
        "twin_group": "{list}. All of these columns say {same}, so one of them is enough.",
        "same": ("nearly the same thing", "the same thing, or nearly", "the same thing"),
        "strangers": "the column {c} has {v} between the numbers",
        "written": "the numbers in the column {c} are stored as text, for example {v}",
        "units": "the column {c} mixes different units, for example {v}",
        "codes_as_numbers": "These codes are damaged when pandas reads the file: {list}.",
        "becomes": "in the column {c}, {a} becomes {b}",
        "namibia": "in the column {c}, NA becomes a blank, although among country codes it stands for Namibia",
        "america": "in the column {c}, NA becomes a blank, although among codes of continents it stands for North America",
        "namibia_why": "Pandas takes the letters NA for “not available”, and so a whole part of the world disappears from your table. The line below tells pandas to leave these letters alone.",
        "excel": "the column {c} contains {v} among other texts, and Excel makes such dates out of entries like 6-25 or SEPT2",
        "century_why": "A year with only two digits can belong to either century, and pandas has to guess which one. Write the years with four digits, so that nobody has to guess.",
        "day_why": "Pandas either stops with an error at such an entry or turns it into a blank. Look up the right date if you can, and leave the cell blank if you cannot.",
        "rows_why": "As long as such rows are in the table, values stand under the wrong names or names stand between the values, and neither an average nor the order by size can be trusted.",
        "few_why": "All the rows with this answer may end up in the exam, so that the model never learns it, or in the training data, so that nobody notices when the model gets it wrong. Collect more rows with this answer if you can.",
        "excel_why": "Excel has overwritten what somebody typed in. Only the original file, or a person who knows what stood there, can bring it back.",
        "impossible": "the column {c} contains {v}, which is a day that does not exist",
        "order": "in the column {c}, the day comes first in some rows and the month comes first in others",
        "styles": "the dates in the column {c} are written in {n} different ways, for example {v}",
        "century": "the column {c} contains {v}, and pandas takes that for the year {y}",
        "variant": "both {a} and {b} are used",
        "spaces": "{a} also appears with other spaces in it",
        "typo": "{a} may be a typing error for {b}",
        "in": "in the column {c}, {v}",
        "should": "{a} should be {b}",
        "lost": "{a} has lost letters for good",
        "untidy_names": "There are hidden spaces in the names of these columns: {list}.",
        "cannot": "the column {c} contains {v}, but {what}",
        "times_rows": "({k} rows)",
        "between": "{what} can only lie between {a} and {b}",
        "not_below": "{what} cannot be below {a}",
        "not_above": "{what} cannot be above {b}",
        "not_negative": "{what} cannot be negative",
        "by_note": "according to your notes, this value",
        "refund": "It is also possible that something was sent back or paid back and written down like this, so look at the rows before you change them.",
        "many_out": "These values make up a large part of the column, so the notes may speak of another unit.",
        "future": "that day has not come yet",
        "never_after": "{a} is never after {b}",
        "never_above": "{a} is never above {b}",
        "decides": "{a} decides {b}",
        "rule_order": "In this table {rule}, except in {k} of {n} rows. In row {i}, for example, the values are {x} and {y}.",
        "rule_formula": "In this table {rule}, except in {k} of {n} rows. Row {i}, for example, says {x}, but calculated from the other columns it should be {y}.",
        "rule_decides": "Wherever the column {a} is {x}, the column {b} is {y}, but in row {i} it says {z}.",
        "in_all": "This happens in {k} of {n} rows.",
        "more_rules": "{n} more rules are broken in some rows of this table.",
        "late_notes": "According to your notes, {list} is only known together with the answer or later.",
        "late_notes_many": "According to your notes, {list} are only known together with the answer or later.",
        "late_why": "Something that only arrives with the answer cannot help you to predict it. Leave it out, because otherwise the score tells you nothing about how the model will do in real use.",
        "late_name": "Judging by its name, {list} is something that is only known after the answer.",
        "late_name_many": "Judging by their names, {list} are things that are only known after the answer.",
        "stray_high": "the highest value in the column {c} is {v}{k}, while the next one below it is {m}",
        "stray_low": "the lowest value in the column {c} is {v}{k}, while the next one above it is {m}",
        "scale_low": "{k} of the {n} values in the column {c} look like the others divided by {f}, so two different units may have been mixed here.",
        "scale_high": "{k} of the {n} values in the column {c} look like the others multiplied by {f}, so two different units may have been mixed here.",
        "sum": "Row {r} is not an ordinary row but the total of other rows, because its column {c} says {v}.",
        "sum_many": "{k} rows are totals of other rows and not ordinary rows, because their column {c} says {v}.",
        "mean": "Row {r} is not an ordinary row but the average of other rows, because its column {c} says {v}.",
        "mean_many": "{k} rows are averages of other rows and not ordinary rows, because their column {c} says {v}.",
        "sum_why": "If these rows stay in the table, every sum counts the same things twice and every average comes out wrong.",
        "scale_where": "All of them have {v} in the column {o}.",
        "scale_why": "An average over two different units means nothing, and a model mistakes the gap between the units for a real difference.",
        "stray_rows": " ({k} rows)",
        "cap_top": "in the column {c}, {k} rows have exactly the highest value, which is {v}",
        "cap_bottom": "in the column {c}, {k} rows have exactly the lowest value, which is {v}",
        "email": "the column {c} contains e-mail addresses",
        "card": "the column {c} contains credit card numbers",
        "iban": "the column {c} contains bank account numbers",
        "national": "the column {c} contains national identity numbers",
        "ssn": "the values in the column {c} are written like US social security numbers",
        "phone": "the column {c} contains phone numbers",
        "ip": "the column {c} contains IP addresses",
        "inside": "the column {c} has an e-mail address in {k} of its texts",
        "leak_one": "The column {c} alone gives away {pct} of the answer.",
        "leak_all": "The column {c} alone gives away the whole answer.",
        "leak_more": "Each of these columns gives away the answer almost on its own: {list}.",
        "leak_filled": "{only} the rows with the answer {v} have something filled in for {list}.",
        "only": ["Almost only", "Only"],
        "leak_along": "The column {list} changes in the same rows.",
        "leak_along_many": "The columns {list} change in the same rows.",
        "leak_next": "Of the columns that are left, {c} tells the most about the answer: {pct} of it.",
        "leak_differs": "Nearly all rows have the same value in {list}, and only the rows with the answer {v} have another one.",
        "leak_empty": "Only the rows with the answer {v} are blank in {list}.",
        "leak_only": "The column {c} is {x} wherever the answer is {v}, and nowhere else.",
        "leak_blank": "This column is only filled in for one of the answers.",
        "with": "A test model scores {a} of 100 points with this column, and {b} points without it.",
        "with_many": "A test model scores {a} of 100 points with these columns, and {b} points without them.",
        "formula": "The answer can be calculated from the other columns: {v}.",
        "any_of": "The answer is {nearly}{v} as soon as one of these columns is set: {list}.",
        "nearly": ["nearly always ", ""],
        "together": "Neither {a} nor {b} knows the answer alone, but together they do.",
        "same_group": "The column {c} has {n} different values, and each of them appears in about {k} rows. A test model scores {a} of 100 points on values it has met before, and {b} on values it has never seen.",
        "time_order": "The answer changes over time, as the column {c} shows. When the rows are shuffled, a test model scores {a} of 100 points. When it is asked about later dates, it scores {b}.",
        "sorted_answers": "Rows with the same answer stand next to each other in this file. If you cut off the last 20% as an exam without shuffling first, the score of a test model drops from {a} to {b} of 100 points.",
        "sorted_number": "Rows next to each other have similar answers in this file. If you cut off the last 20% as an exam without shuffling first, the score of a test model drops from {a} to {b} of 100 points.",
        "contradictions": "{rows} rows look exactly like another row but have a different answer. Because of them, even a perfect model stops at {p}.",
        "contradictions_number": "Some rows are equal in every column and still have different answers. Because of them, even a perfect model explains no more than {p} of the differences.",
        "wrong_next": "In row {i} the file says {a}, and the model says {b}.",
        "wrong_answers": "About {pct} of the answers do not fit the rest of the table, and that is more than unusual rows normally explain. In row {i}, for example, the file says {a}, but a test model that never saw this row says {b}.",
        "class_balance": "In {pct} of the rows the answer is {a}. A model that always says {a} is right that often without having learnt anything.",
        "few": "The answer {a} appears in only {k} rows, which is too few to learn from and too few to be examined on.",
        "rows_per_column": "This table has only {rows} rows for its {columns} columns.",
        "unanswered_rows": "{rows} rows have no answer.",
        "signal": "A test model scores {v} of 100 points here, which means that the columns say almost nothing about the answer.",
        "signal_rest": "Without {list}, a test model scores {v} of 100 points, which means that the other columns say almost nothing about the answer.",
        "shared_groups": "In {pct} of the test rows, the column {c} has a value that the training file already knows. A test model scores {a} of 100 points on values it knows, and {b} on new ones.",
        "time_overlap": "According to the column {c}, {pct} of the training rows are later than the middle of the test file. A test model scores {a} of 100 points when it knows later days, and {b} when it does not.",
        "told_apart": "When a test model has to say from which of the two files a row comes, it scores {v} of 100 points. If the files were alike, it could only guess.",
        "shared_rows": "{rows} rows of the test file are also in the training file.",
        "new_categories": "The test file contains values that never appear in the training file: {list}.",
        "moved_blank": "the column {c} is {p} blank in the training file and {q} blank in the test file",
        "moved_number": "the middle value of the column {c} is {p} in the training file and {q} in the test file",
        "moved_word": "in the column {c}, {v} makes up {p} of the training rows and {q} of the test rows",
        "missing": "the column {c} is missing in the test file",
        "extra": "the column {c} is only in the test file",
        "type": "the column {c} holds numbers in one file and text in the other, for example {v}",
        "more": "and {n} more",
        "about": "about {v}",
        "and": ", and ",
    },
    "tr": {
        "empty_cells": "Tablodaki bütün hücrelerin {pct} kadarı boş.",
        "blank_rows": "{k} satır tamamen boş ve hiçbir bilgi taşımıyor.",
        "header": "{k} satırda sütun adları yeniden yazılmış. Bu, genellikle birkaç dosya tek dosyada birleştirildiğinde olur.",
        "shifted": "Tabloda {k} kaymış satır var, ilki {i}. satır: {c} sütunundan başlayarak bütün hücrelerin {by} {way} durması gerekiyor. Öteki testler bu satırları düzeltilmiş hâliyle inceledi.",
        "short": "Tabloda {k} satır erken bitiyor, ilki {i}. satır: burada {b} hücre olması gerekirken {a} hücre var. Eksik olan son hücre değilse ondan sonraki bütün değerler yanlış sütunun altında duruyor.",
        "by": ["bir sütun daha", "iki sütun daha", "üç sütun daha"],
        "way": ["solda", "sağda"],
        "blank": "{c} sütununun {p} kadarı boş",
        "disguised_blanks": "{list}. Bunlar “değer yok” demenin farklı yollarına benziyor, ama pandas bunları boş hücre olarak değil, sıradan birer değer olarak görüyor.",
        "polluted": "Sayı sütununda durdukları için bütün ortalamalara da karışıyorlar.",
        "or_more": "{c} sütunundaki {v}, “bu kadar ya da daha fazlası” anlamına da gelebilir; önce bunu kontrol et.",
        "times": "{c} sütununda {v} yazıyor ({k} kez)",
        "zero_blanks": "{list}. Bu sıfırların gerçekten ölçülmüş değerler mi, yoksa kimsenin yazmadığı değerlerin yerine konmuş sayılar mı olduğunu kontrol et.",
        "never_zero": "{list}. Burada 0 değeri mümkün olmadığı için bu sıfırlar büyük ihtimalle ölçüm yapılmadığını gösteriyor.",
        "zeros": "{c} sütunu {k} satırda 0, ondan sonraki en küçük değer ise {v}",
        "duplicate_rows": "{rows} satır başka bir satırın kopyası ve bu kadarı tesadüfle açıklanamaz.",
        "besides": "(Bu karşılaştırmada hesaba katılmayanlar: {list}.)",
        "copies_exam": "Kopyalar hem eğitim verisine hem sınava düştüğünde deneme modeli 100 üzerinden {met} puan alıyor. Kopyalar ayrı tutulduğunda ise puanı {new} oluyor.",
        "constant_columns": "Bütün satırlarda aynı değer duruyor: {list}.",
        "twin_columns": "{list}. Her çiftteki iki sütun {same} söylüyor, bu yüzden birini tutmak yeterli.",
        "twin_groups": "{list}. Her gruptaki sütunlar {same} söylüyor, bu yüzden birini tutmak yeterli.",
        "twin_pair": "{list}. Bu iki sütun {same} söylüyor, bu yüzden birini tutmak yeterli.",
        "twin_group": "{list}. Bu sütunların hepsi {same} söylüyor, bu yüzden birini tutmak yeterli.",
        "same": ("neredeyse aynı şeyi", "aynı ya da neredeyse aynı şeyi", "aynı şeyi"),
        "strangers": "{c} sütununda sayıların arasında {v} var",
        "written": "{c} sütunundaki sayılar yazı olarak kaydedilmiş, örneğin {v}",
        "units": "{c} sütununda farklı birimler birbirine karışmış, örneğin {v}",
        "codes_as_numbers": "Pandas dosyayı okurken şu kodlar bozuluyor: {list}.",
        "becomes": "{c} sütunundaki {a} değeri {b} oluyor",
        "namibia": "{c} sütunundaki NA boş hücre sayılıyor, oysa ülke kodları arasında Namibya anlamına geliyor",
        "america": "{c} sütunundaki NA boş hücre sayılıyor, oysa kıta kodları arasında Kuzey Amerika anlamına geliyor",
        "namibia_why": "Pandas, NA harflerini “veri yok” anlamında okur ve böylece dünyanın bir parçası tablondan silinir. Aşağıdaki satır, pandas'ın bu harflere dokunmamasını sağlar.",
        "excel": "{c} sütununda başka yazıların arasında {v} var; Excel, 6-25 ya da SEPT2 gibi yazıları kendiliğinden böyle tarihlere çevirir",
        "century_why": "Yalnızca iki rakamla yazılan bir yıl iki yüzyıldan birine ait olabilir ve pandas hangisi olduğunu tahmin etmek zorunda kalır. Yılları dört rakamla yazarsan kimsenin tahmin etmesi gerekmez.",
        "day_why": "Pandas böyle bir tarihle karşılaşınca ya hata verip durur ya da hücreyi boş bırakır. Mümkünse doğru tarihi bul, bulamıyorsan hücreyi boş bırak.",
        "rows_why": "Bu satırlar tabloda kaldığı sürece değerler yanlış sütunlarda ya da sütun adları değerlerin arasında durur. O zaman ne ortalamalara ne de büyüklüğe göre sıralamaya güvenebilirsin.",
        "few_why": "Bu cevabı taşıyan satırların hepsi sınava düşebilir ve model bu cevabı hiç öğrenemez. Hepsi eğitim verisinde kalırsa da modelin bu cevapta yanıldığını kimse fark etmez. Mümkünse bu cevabı taşıyan daha çok satır topla.",
        "excel_why": "Excel, birinin yazdığı metnin yerine kendi ürettiği tarihi koymuş. Doğrusunu ancak ilk dosya ya da orada ne yazdığını bilen biri geri getirebilir.",
        "impossible": "{c} sütununda {v} yazıyor, oysa takvimde böyle bir gün yok",
        "order": "{c} sütununda bazı satırlarda önce gün, bazılarında önce ay yazılmış",
        "styles": "{c} sütunundaki tarihler {n} ayrı biçimde yazılmış, örneğin {v}",
        "century": "{c} sütununda {v} yazıyor ve pandas bunu {y} yılı olarak anlıyor",
        "variant": "hem {a} hem de {b} yazımı kullanılmış",
        "spaces": "{a} metni farklı boşluklarla da yazılmış",
        "typo": "{a} yazımı, {b} için bir yazım hatası olabilir",
        "in": "{c} sütununda {v}",
        "should": "{a} yazıyor, doğrusu {b} olmalı",
        "lost": "{a} metninin bazı harfleri kalıcı olarak kaybolmuş",
        "untidy_names": "Şu sütun adlarında gözle görülmeyen boşluklar var: {list}.",
        "cannot": "{c} sütununda {v} yazıyor, oysa {what}",
        "times_rows": "({k} satır)",
        "between": "{what} yalnızca {a} ile {b} arasında olabilir",
        "not_below": "{what} {a} değerinin altında olamaz",
        "not_above": "{what} {b} değerinin üstünde olamaz",
        "not_negative": "{what} sıfırdan küçük olamaz",
        "by_note": "notlarına göre bu değer",
        "refund": "Bir iade ya da geri ödeme de böyle yazılmış olabilir, bu yüzden değiştirmeden önce satırlara bak.",
        "many_out": "Bu değerler sütunun büyük bir kısmını oluşturuyor; notlarda başka bir birimden söz ediliyor olabilir.",
        "future": "o gün henüz gelmedi",
        "never_after": "{a}, {b} tarihinden sonra olmuyor",
        "never_above": "{a}, {b} değerinden büyük olmuyor",
        "decides": "{a} belliyse {b} de belli",
        "rule_order": "Bu tabloda {rule}, ama {n} satırın {k} tanesi bu kurala uymuyor. Örneğin {i}. satırda {x} ve {y} yazıyor.",
        "rule_formula": "Bu tabloda {rule} eşitliği geçerli, ama {n} satırın {k} tanesi buna uymuyor. Örneğin {i}. satırda {x} yazıyor, oysa öteki sütunlardan hesaplayınca {y} çıkıyor.",
        "rule_decides": "{a} sütununda {x} yazan satırların {b} değeri {y}, ama {i}. satırda {z} yazıyor.",
        "in_all": "Bu durum {n} satırın {k} tanesinde görülüyor.",
        "more_rules": "Bu tablonun bazı satırlarında bozulan {n} kural daha var.",
        "late_notes": "Notlarına göre {list} ancak cevapla birlikte ya da cevaptan sonra biliniyor.",
        "late_notes_many": "Notlarına göre {list} ancak cevapla birlikte ya da cevaptan sonra biliniyor.",
        "late_why": "Ancak cevapla birlikte öğrenilen bir bilgi, cevabı tahmin etmene yardımcı olamaz. Bu bilgiyi çıkar, yoksa modelin aldığı puan gerçek kullanımda ne yapacağı hakkında bir şey söylemez.",
        "late_name": "Adına bakılırsa {list} ancak cevaptan sonra bilinen bir şey.",
        "late_name_many": "Adlarına bakılırsa {list} ancak cevaptan sonra bilinen şeyler.",
        "stray_high": "{c} sütunundaki en yüksek değer {v}{k}, ondan bir önceki değer ise {m}",
        "stray_low": "{c} sütunundaki en düşük değer {v}{k}, ondan bir sonraki değer ise {m}",
        "scale_low": "{c} sütunundaki {n} değerin {k} tanesi, ötekilerin {f} sayısına bölünmüş hâline benziyor. Bu sütunda iki farklı birim birbirine karışmış olabilir.",
        "scale_high": "{c} sütunundaki {n} değerin {k} tanesi, ötekilerin {f} ile çarpılmış hâline benziyor. Bu sütunda iki farklı birim birbirine karışmış olabilir.",
        "sum": "{r} numaralı satır sıradan bir satır değil, başka satırların toplamı: {c} sütununda {v} yazıyor.",
        "sum_many": "{k} satır başka satırların toplamı, yani sıradan satırlar değil: {c} sütununda {v} yazıyor.",
        "mean": "{r} numaralı satır sıradan bir satır değil, başka satırların ortalaması: {c} sütununda {v} yazıyor.",
        "mean_many": "{k} satır başka satırların ortalaması, yani sıradan satırlar değil: {c} sütununda {v} yazıyor.",
        "sum_why": "Bu satırlar tabloda kalırsa toplamlarda aynı şeyler iki kez sayılır ve bütün ortalamalar yanlış çıkar.",
        "scale_where": "Bunların hepsinde {o} sütununda {v} yazıyor.",
        "scale_why": "İki farklı birimin ortalaması hiçbir şey anlatmaz. Model de birimler arasındaki farkı gerçek bir fark sanır.",
        "stray_rows": " ({k} satır)",
        "cap_top": "{c} sütununda {k} satır tam olarak en yüksek değeri, yani {v} değerini taşıyor",
        "cap_bottom": "{c} sütununda {k} satır tam olarak en düşük değeri, yani {v} değerini taşıyor",
        "email": "{c} sütununda e-posta adresleri var",
        "card": "{c} sütununda kredi kartı numaraları var",
        "iban": "{c} sütununda banka hesap numaraları var",
        "national": "{c} sütununda kimlik numaraları var",
        "ssn": "{c} sütunundaki değerler ABD sosyal güvenlik numarası biçiminde yazılmış",
        "phone": "{c} sütununda telefon numaraları var",
        "ip": "{c} sütununda IP adresleri var",
        "inside": "{c} sütunundaki {k} metnin içinde e-posta adresi geçiyor",
        "leak_one": "{c} sütunu tek başına cevabın {pct} kadarını ele veriyor.",
        "leak_all": "{c} sütunu tek başına cevabın tamamını ele veriyor.",
        "leak_more": "Şu sütunların her biri cevabı neredeyse tek başına ele veriyor: {list}.",
        "leak_filled": "{only} cevabı {v} olan satırlarda dolu olanlar: {list}.",
        "only": ["Neredeyse yalnızca", "Yalnızca"],
        "leak_along": "Aynı satırlarda değişen bir sütun daha var: {list}.",
        "leak_along_many": "Aynı satırlarda değişen başka sütunlar da var: {list}.",
        "leak_next": "Geriye kalan sütunlar arasında cevap hakkında en çok şeyi {c} söylüyor: cevabın {pct} kadarını.",
        "leak_differs": "Neredeyse her yerde aynı olup yalnızca cevabı {v} olan satırlarda değişenler: {list}.",
        "leak_empty": "Yalnızca cevabı {v} olan satırlarda boş olanlar: {list}.",
        "leak_only": "{c} sütununda yalnızca cevabı {v} olan satırlarda {x} yazıyor, başka hiçbir satırda yazmıyor.",
        "leak_blank": "Bu sütun yalnızca cevaplardan biri için doldurulmuş.",
        "with": "Deneme modeli bu sütunla 100 üzerinden {a} puan, bu sütun olmadan {b} puan alıyor.",
        "with_many": "Deneme modeli bu sütunlarla 100 üzerinden {a} puan, bu sütunlar olmadan {b} puan alıyor.",
        "formula": "Cevap, öteki sütunlardan hesaplanabiliyor: {v}.",
        "any_of": "Şu sütunlardan biri işaretliyse cevap {nearly}{v} oluyor: {list}.",
        "nearly": ["neredeyse her zaman ", ""],
        "together": "{a} ve {b} cevabı tek başına bilmiyor, ama ikisi birlikte biliyor.",
        "same_group": "{c} sütununda {n} farklı değer var ve her biri yaklaşık {k} satırda geçiyor. Deneme modeli daha önce gördüğü değerlerde 100 üzerinden {a} puan, ilk kez gördüğü değerlerde {b} puan alıyor.",
        "time_order": "{c} sütununun gösterdiği gibi cevap zamanla değişiyor. Satırlar karıştırıldığında deneme modeli 100 üzerinden {a} puan alıyor. Daha sonraki tarihler sorulduğunda ise puanı {b} oluyor.",
        "sorted_answers": "Bu dosyada cevabı aynı olan satırlar yan yana duruyor. Satırları karıştırmadan son %20'yi sınav için ayırırsan deneme modelinin puanı 100 üzerinden {a} yerine {b} oluyor.",
        "sorted_number": "Bu dosyada yan yana duran satırların cevapları birbirine yakın. Satırları karıştırmadan son %20'yi sınav için ayırırsan deneme modelinin puanı 100 üzerinden {a} yerine {b} oluyor.",
        "contradictions": "{rows} satır başka bir satırla tamamen aynı, ama cevabı farklı. Bu yüzden kusursuz bir modelin başarısı bile {p} düzeyinde kalır.",
        "contradictions_number": "Bütün sütunları aynı olduğu hâlde cevabı farklı olan satırlar var. Bu yüzden kusursuz bir model bile farkların en çok {p} kadarını açıklayabilir.",
        "wrong_next": "{i}. satırda dosyada {a} yazıyor, model ise {b} diyor.",
        "wrong_answers": "Cevapların yaklaşık {pct} kadarı tablonun geri kalanıyla uyuşmuyor ve bu, sıra dışı satırlarla açıklanabilecek orandan fazla. Örneğin {i}. satırda dosyada {a} yazıyor, o satırı hiç görmemiş olan deneme modeli ise {b} diyor.",
        "class_balance": "Satırların {pct} kadarında cevap {a}. Her soruya {a} diyen bir model, hiçbir şey öğrenmeden bu kadar doğru sonuç verir.",
        "few": "{a} cevabı yalnızca {k} satırda var. Bu sayı hem öğrenmek hem de sınamak için çok az.",
        "rows_per_column": "Bu tabloda {columns} sütuna karşılık yalnızca {rows} satır var.",
        "unanswered_rows": "{rows} satırda cevap yazmıyor.",
        "signal": "Deneme modeli burada 100 üzerinden {v} puan alıyor. Bu, sütunların cevap hakkında neredeyse hiçbir şey söylemediğini gösteriyor.",
        "signal_rest": "{list} olmadan deneme modeli 100 üzerinden {v} puan alıyor. Bu, öteki sütunların cevap hakkında neredeyse hiçbir şey söylemediğini gösteriyor.",
        "shared_groups": "Sınav satırlarının {pct} kadarında, {c} sütunundaki değer eğitim dosyasında da geçiyor. Deneme modeli bildiği değerlerde 100 üzerinden {a} puan, yeni değerlerde {b} puan alıyor.",
        "time_overlap": "{c} sütununa göre eğitim satırlarının {pct} kadarı, sınav dosyasının ortasındaki tarihten daha yeni. Deneme modeli sonraki günleri bildiğinde 100 üzerinden {a} puan, bilmediğinde {b} puan alıyor.",
        "told_apart": "Deneme modeline bir satırın hangi dosyadan geldiği sorulduğunda 100 üzerinden {v} puan alıyor. İki dosya birbirine benzeseydi bunu ancak rastgele tahmin edebilirdi.",
        "shared_rows": "Sınav dosyasındaki {rows} satır eğitim dosyasında da bulunuyor.",
        "new_categories": "Sınav dosyasında, eğitim dosyasında hiç geçmeyen değerler var: {list}.",
        "moved_blank": "{c} sütununun eğitim dosyasında {p}, sınav dosyasında {q} kadarı boş",
        "moved_number": "{c} sütununun ortanca değeri eğitim dosyasında {p}, sınav dosyasında {q}",
        "moved_word": "{c} sütunundaki {v} değerinin payı eğitim dosyasında {p}, sınav dosyasında {q}",
        "missing": "{c} sütunu sınav dosyasında yok",
        "extra": "{c} sütunu yalnızca sınav dosyasında var",
        "type": "{c} sütunu dosyaların birinde sayı, ötekinde yazı olarak duruyor, örneğin {v}",
        "more": "ve {n} tane daha",
        "about": "yaklaşık {v}",
        "and": ", ayrıca ",
    },
}

ONE_TR = {  # Turkish needs no plural, so only a few sentences sound odd for a single one
    "shifted": "{i}. satır kaymış: {c} sütunundan başlayarak bütün hücrelerin {by} {way} durması gerekiyor. Öteki testler bu satırı düzeltilmiş hâliyle inceledi.",
    "short": "{i}. satır erken bitiyor: {b} hücre olması gerekirken {a} hücre var. Eksik olan son hücre değilse ondan sonraki bütün değerler yanlış sütunun altında duruyor.",
    "duplicate_rows": "1 satır başka bir satırın kopyası ve bu, tesadüfle açıklanamaz.",
}
ONE = {  # what English says of a single one
    "duplicate_rows": "1 row is a copy of another row, and coincidence does not explain that.",
    "more_rules": "1 more rule is broken in some rows of this table.",
    "contradictions": "1 row looks exactly like another row but has a different answer. Because of it, even a perfect model stops at {p}.",
    "few": "The answer {a} appears in only 1 row, which is too few to learn from and too few to be examined on.",
    "unanswered_rows": "1 row has no answer.",
    "shared_rows": "1 row of the test file is also in the training file.",
    "broken": "1 row had more cells than the table has columns, so it was left out.",
    "blank_rows": "1 row is completely blank and holds no information at all.",
    "header": "1 row holds the names of the columns once more. This usually happens when several files were put together into one.",
    "short": "Row {i} ends early: it has {a} cells instead of {b}. If the missing cell is not the last one, all the values after it stand under the wrong names.",
    "shifted": "Row {i} is shifted: from the column {c} on, every cell belongs {by} further to the {way}. The other tests already see it put right.",
    "doubts": "worth a look: row {rows}",
}


def counted(say, key, n, lang):
    """The sentence for one, or for many."""
    return (ONE if lang == "en" else ONE_TR).get(key, say[key]) if n == 1 else say[key]


WHY = {
    "en": {
        "empty_cells": "Many programs refuse to work with blank cells, so sooner or later you have to fill them. Whatever you fill in is your own guess and not data, so it is better to know how much of the table that would be.",
        "emptiest_column": "If you fill a column that is mostly blank, most of it is made up by you. The fact that a cell is blank can still be useful information, so the code below keeps that and drops the rest.",
        "disguised_blanks": "If you leave them as they are, they either count as a category of their own or pull the average in a wrong direction. The code below turns them into real blanks.",
        "zero_blanks": "Zeros that lie far below every other value pull the average down. If they stand for missing values, turn them into blanks. If they were really measured, leave them alone.",
        "duplicate_rows": "When a copy ends up both in the training data and in the exam, the exam contains a question that the model has already seen. The score then looks better than the model really is, so remove the copies before you split the table.",
        "constant_columns": "A column that never changes cannot explain why one row differs from another. It only takes up space, so you can drop it without losing anything.",
        "twin_columns": "With both columns in the table, a model hears the same thing twice and splits the importance between the two. Each of them then looks less important than it really is.",
        "mixed_columns": "Pandas keeps such a column as text. You cannot calculate an average with it, and sorting it by size gives a wrong order, until the numbers have been separated from the text.",
        "codes_as_numbers": "Pandas takes such codes for numbers and changes them without a warning, and afterwards nobody can tell what stood there before. That is why the column has to be read as text from the very beginning.",
        "date_trouble": "Pandas guesses the order of day and month row by row. The same entry, such as 03/04, can become a day in March in one row and a day in April in another, and you will not see any error.",
        "spelling_variants": "You can see that these mean the same thing, but for a computer they are different categories. Every count per category is therefore split up until the spelling is the same everywhere.",
        "broken_letters": "At some point this text was read with the wrong alphabet and then saved like that. These entries no longer match the same names in other tables, so they have to be put right first.",
        "untidy_names": 'The name looks right on the screen, but df["name"] still stops with a KeyError, because the real name contains a space that you cannot see. The code below removes these spaces.',
        "impossible_values": "A value like this is either a typing error or a code for something else. As long as it stands in the table, it goes into every average and distorts it.",
        "broken_rules": "Nobody wrote this rule down. It was found in the table itself, because nearly every row follows it. The few exceptions are usually typing errors or shifted cells, but some may be real special cases, and the mistake can be in any of the columns involved. Look at these rows before you change anything.",
        "stray_values": "A value this far away from the others is often a typing error, but sometimes it is the most interesting row in the table. Look at the row before you delete anything.",
        "capped_values": "Everything that lay beyond this limit was probably written down as the limit itself. A model learns from this that nothing ever goes further. The code below marks these rows, because the true values cannot be brought back.",
        "personal_data": "Anyone who gets hold of this file can find out who these people are. Before you share the table, replace each of these entries with a number. Names and addresses are not recognised by this test, so please look for them yourself.",
        "answer_leak": "Ask yourself whether you would know this before the answer is known. If not, drop it, because the model looks brilliant now and will fail in real use, where this information does not exist yet. If you would know it in time, it is simply a strong column and you can keep it.",
        "formula_leak": "The parts of a total are usually known only together with the total. If you already have the parts at the moment of the prediction, you can calculate the answer and do not need a model. If you do not have them yet, leave these columns out.",
        "known_too_late": "Ask yourself whether you will know this at the moment of the prediction. If not, leave it out, because the model looks good now and will have nothing to go by in real use. If you will know it in time, say so in the notes, and this question will not come up again.",
        "same_group": "Think about whether the model will meet new ones later. If it will, examine it on ones it has never seen, because otherwise the score only shows how well it remembers the old ones.",
        "time_order": "In real use, a model is asked about the future. If you shuffle the rows before you examine it, it has already seen later days while learning, and the score comes out too high. Let it learn from the older rows and examine it on the newest ones.",
        "sorted_answers": "The last part of such a file holds answers that the model has never met while learning. Shuffle the rows before you split the table, unless the order is that of time. In that case the last part is the honest exam, and you should leave the order as it is.",
        "contradictions": "If equal rows have different answers, something that decides the answer is missing from these columns. A better model will not help with that, but one more column might.",
        "wrong_answers": "Some of these answers may be wrong, and others only belong to unusual rows. Only a person can tell the difference, so start with the rows listed here, because they are the most doubtful ones. Wrong answers do harm twice: a model learns them along with the rest, and an exam that contains them gives good models a bad mark.",
        "class_balance": "A high share of correct answers means nothing in this table. Check for every single answer how often the model recognises it.",
        "rows_per_column": "With so few rows, some column will match the answer by pure luck, and a model takes that for a real connection. Collect more rows or use fewer columns.",
        "unanswered_rows": "A model cannot learn anything from rows without an answer, and many libraries stop with an error when they meet one. Leave these rows out before you train.",
        "signal": "A bigger model will not help here. Either the thing that decides the answer is not in this table, or there are too few rows to see it.",
        "shared_rows": "The exam contains questions that the model has already seen while learning. Part of its score is therefore only memory, so remove these rows from one of the two files.",
        "shared_groups": "The exam mostly asks about ones that the model already knows. If it will meet new ones in real use, this score promises more than the model can keep.",
        "time_overlap": "In real use nobody knows the days to come, but here the model may look at them while learning. Let it learn from the past and examine it on the future.",
        "told_apart": "The two files do not hold the same kind of rows, even if no single column shows it. A score that was measured on one of them may therefore not hold for the other.",
        "new_categories": "The model has never met these values, so it does not know what to do with them. Some libraries even stop with an error at this point.",
        "drift": "The two files differ here, so what a model learnt from one of them may no longer be right for the other.",
        "unmatched_columns": "A model that was trained with a column will not run on a file that does not have it. Such a column was often removed on purpose, because it gives the answer away. If that is so, leave it out of the training as well.",
    },
    "tr": {
        "empty_cells": "Birçok program boş hücreyle çalışmaz, bu yüzden er ya da geç bu hücreleri doldurman gerekir. Yazacağın her şey veri değil, senin tahminin olur; bunun tablonun ne kadarını kapsadığını baştan bilmek iyidir.",
        "emptiest_column": "Çoğu boş olan bir sütunu doldurursan değerlerin çoğunu sen uydurmuş olursun. Yine de bir hücrenin boş olması başlı başına bir bilgi olabilir. Aşağıdaki kod bu bilgiyi saklar, sütunun geri kalanını çıkarır.",
        "disguised_blanks": "Oldukları gibi bırakırsan ya ayrı bir kategori sayılırlar ya da ortalamayı bozarlar. Aşağıdaki kod bunları gerçek boş hücreye çevirir.",
        "zero_blanks": "Öteki bütün değerlerin çok altında kalan sıfırlar ortalamayı aşağı çeker. Eksik değerlerin yerine yazılmışlarsa bunları boş hücreye çevir, gerçekten ölçülmüşlerse olduğu gibi bırak.",
        "duplicate_rows": "Bir kopya hem eğitim verisine hem sınava düşerse sınavda modelin daha önce gördüğü bir soru olur. Model de olduğundan iyi görünür. Bu yüzden tabloyu bölmeden önce kopyaları sil.",
        "constant_columns": "Hiç değişmeyen bir sütun, satırların birbirinden neden farklı olduğunu açıklayamaz. Yalnızca yer kapladığı için onu çıkarınca hiçbir şey kaybetmezsin.",
        "twin_columns": "İkisi de tabloda kalırsa model aynı bilgiyi iki kez alır ve önemi aralarında paylaştırır. Böylece her biri olduğundan daha önemsiz görünür.",
        "mixed_columns": "Pandas böyle bir sütunu yazı olarak tutar. Sayılar yazıdan ayrılana kadar sütunun ortalamasını alamazsın, büyüklüğe göre sıraladığında da yanlış bir sıra elde edersin.",
        "codes_as_numbers": "Pandas bu kodları sayı sanır ve hiçbir uyarı vermeden değiştirir. Sonradan bakan kimse orada önceden ne yazdığını anlayamaz. Bu yüzden sütunun en baştan yazı olarak okunması gerekir.",
        "date_trouble": "Pandas, günün mü yoksa ayın mı önce geldiğini her satırda yeniden tahmin eder. Örneğin 03/04 bir satırda mart, başka bir satırda nisan ayına ait bir gün olabilir ve sen hiçbir hata mesajı görmezsin.",
        "spelling_variants": "Sen bunların aynı şey olduğunu görürsün, ama bilgisayar için bunlar farklı kategorilerdir. Yazım her yerde aynı olana kadar kategori başına yapılan bütün sayımlar bölünmüş çıkar.",
        "broken_letters": "Bu metin bir zamanlar yanlış alfabeyle okunmuş ve öyle kaydedilmiş. Bu hâliyle başka tablolardaki aynı adlarla eşleşmez, bu yüzden önce düzeltilmesi gerekir.",
        "untidy_names": 'Ad ekranda doğru görünür, ama asıl adın içinde göremediğin bir boşluk olduğu için df["ad"] yazınca KeyError hatası alırsın. Aşağıdaki kod bu boşlukları siler.',
        "impossible_values": "Böyle bir değer ya bir yazım hatasıdır ya da başka bir şeyi anlatan bir koddur. Tabloda kaldığı sürece bütün ortalamalara karışır ve onları bozar.",
        "broken_rules": "Bu kuralı kimse yazmadı; neredeyse bütün satırlar uyduğu için tablonun kendisinden çıkarıldı. Uymayan birkaç satır genellikle yazım hatası ya da kaymış hücredir, ama gerçek istisnalar da olabilir. Hata, kuralda geçen sütunların herhangi birinde olabilir; bu yüzden bir şeyi değiştirmeden önce bu satırlara bak.",
        "stray_values": "Ötekilerden bu kadar uzak bir değer çoğu zaman yazım hatasıdır, ama bazen de tablonun en ilginç satırıdır. Bir şey silmeden önce o satıra bak.",
        "capped_values": "Bu sınırın ötesindeki her değer büyük ihtimalle sınırın kendisi olarak yazılmış. Model de buradan, hiçbir değerin bu sınırı aşmadığını öğrenir. Gerçek değerler geri getirilemeyeceği için aşağıdaki kod yalnızca bu satırları işaretler.",
        "personal_data": "Bu dosyayı eline geçiren herkes bu kişilerin kim olduğunu bulabilir. Tabloyu paylaşmadan önce bu bilgilerin her birinin yerine bir numara koy. Bu test adları ve adresleri tanımaz, onları kendin kontrol etmelisin.",
        "answer_leak": "Kendine şunu sor: Cevap belli olmadan önce bunu bilebilir miydim? Yanıtın hayırsa bu sütunu çıkar, çünkü model şimdi harika görünür, ama bu bilginin henüz bulunmadığı gerçek kullanımda başarısız olur. Yanıtın evetse bu yalnızca güçlü bir sütundur ve tabloda kalabilir.",
        "formula_leak": "Bir toplamın parçaları genellikle ancak toplamla birlikte bilinir. Tahmin anında parçalar elindeyse cevabı hesaplayabilirsin ve modele ihtiyacın kalmaz. Parçalar o anda elinde değilse bu sütunları çıkar.",
        "known_too_late": "Kendine şunu sor: Tahmin yapacağım anda bunu biliyor olacak mıyım? Yanıtın hayırsa bu bilgiyi çıkar, çünkü model şimdi iyi görünür, ama gerçek kullanımda dayanacağı bir şey kalmaz. Yanıtın evetse bunu notlara yaz, bu soru bir daha karşına çıkmaz.",
        "same_group": "Modelin ileride yenileriyle karşılaşıp karşılaşmayacağını düşün. Karşılaşacaksa onu hiç görmedikleriyle sına, yoksa aldığı puan yalnızca eskileri ne kadar iyi hatırladığını gösterir.",
        "time_order": "Gerçek kullanımda modele gelecek sorulur. Sınavdan önce satırları karıştırırsan model öğrenirken sonraki günleri de görmüş olur ve puanı olduğundan yüksek çıkar. Modeli eski satırlarla eğit, en yeni satırlarla sına.",
        "sorted_answers": "Böyle bir dosyanın son kısmında, modelin öğrenirken hiç karşılaşmadığı cevaplar kalır. Tabloyu bölmeden önce satırları karıştır. Satırlar zamana göre sıralıysa bunu yapma; o durumda dürüst sınav son kısımdır.",
        "contradictions": "Aynı satırların cevapları farklıysa cevabı belirleyen bir şey bu sütunlarda eksik demektir. Daha iyi bir model bunu çözemez, ama yeni bir sütun çözebilir.",
        "wrong_answers": "Bu cevapların bir kısmı yanlış olabilir, bir kısmı ise yalnızca sıra dışı satırlara aittir. Bunu ancak bir insan ayırt edebilir. İncelemeye burada yazan satırlardan başla, çünkü en şüpheli olanlar bunlar. Yanlış cevaplar iki kez zarar verir: Model bunları da öğrenir, içinde yanlış cevap bulunan bir sınav da iyi modele düşük not verir.",
        "class_balance": "Bu tabloda doğru cevap oranının yüksek olması bir anlam taşımaz. Modelin her bir cevabı ne kadar iyi tanıdığına ayrı ayrı bak.",
        "rows_per_column": "Satır sayısı bu kadar azken bir sütun yalnızca şans eseri cevapla uyuşabilir ve model bunu gerçek bir ilişki sanır. Daha çok satır topla ya da daha az sütun kullan.",
        "unanswered_rows": "Model, cevabı olmayan satırlardan bir şey öğrenemez; birçok kütüphane de böyle bir satırla karşılaşınca hata verir. Eğitimden önce bu satırları çıkar.",
        "signal": "Burada daha büyük bir model işe yaramaz. Ya cevabı belirleyen şey bu tabloda yok ya da onu görmeye yetecek kadar satır yok.",
        "shared_rows": "Sınavda modelin öğrenirken gördüğü sorular var. Bu yüzden puanının bir kısmı yalnızca ezberdir; bu satırları iki dosyanın birinden sil.",
        "shared_groups": "Sınavda çoğunlukla modelin önceden tanıdıkları soruluyor. Model gerçek kullanımda yenileriyle karşılaşacaksa bu puan, modelin yapabileceğinden fazlasını vadeder.",
        "time_overlap": "Gerçek kullanımda sonraki günleri kimse bilmez, ama burada model öğrenirken o günleri de görebiliyor. Modeli geçmişle eğit, gelecekle sına.",
        "told_apart": "Tek bir sütuna bakınca görünmese bile iki dosyada aynı türden satırlar yok. Bu yüzden birinde ölçülen puan ötekinde geçerli olmayabilir.",
        "new_categories": "Model bu değerlerle hiç karşılaşmadığı için onlarla ne yapacağını bilmez. Bazı kütüphaneler bu noktada hata verip durur.",
        "drift": "İki dosya burada birbirinden ayrılıyor. Bu yüzden modelin birinden öğrendiği şey, ötekinde artık doğru olmayabilir.",
        "unmatched_columns": "Bir sütunla eğitilen model, o sütunun bulunmadığı dosyada çalışmaz. Böyle bir sütun çoğu zaman cevabı ele verdiği için bilerek çıkarılmıştır. Öyleyse onu eğitim verisinden de çıkar.",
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
        more = SAY[lang]["more"].format(n=len(items) - most)
        return "; ".join(items[:most]) + (" " if lang == "tr" else "; ") + more  # Turkish has no comma before its "and"
    return "; ".join(items)


def _capital(text):
    return text[:1].upper() + text[1:] if text[:1].islower() and " " in text and text.split()[0] in ("in", "the") else text


def tell(r, lang, target=None):
    """What was found, in plain sentences."""
    return _capital(_tell(r, lang, target).replace("….", "…"))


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
        return some(say["in"].format(c=f[0], v=say["and"].join(_spelled(x, say) for x in f[1][:2])) for f in d["columns"]) + "."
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
            say["stray_high" if f[2] > f[3] else "stray_low"].format(
                c=f[0], v=v(f[2]), m=v(f[3]), k=say["stray_rows"].format(k=n(f[1])) if f[1] > 1 else ""
            )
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
    if r.test in ("codes_as_numbers", "date_trouble", "mixed_columns"):  # some kinds of trouble have a reason of their own
        own = {"namibia": "namibia", "america": "namibia", "excel": "excel", "century": "century", "impossible": "day"}
        own |= dict.fromkeys(("shifted", "short", "header"), "rows")
        kinds = dict.fromkeys(own.get(f[3] if r.test == "codes_as_numbers" else f[1]) for f in r.details["columns"])
        return " ".join(SAY[lang][f"{k}_why"] if k else WHY[lang][r.test] for k in kinds)
    if r.test == "class_balance":
        return " ".join([WHY[lang][r.test]] * (r.value >= 0.9) + [SAY[lang]["few_why"]] * (r.details["rows"] < 10))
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
