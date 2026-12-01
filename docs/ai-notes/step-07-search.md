# Step 7: SearchService

**Asked:** `SearchService.search(criteria)` in the style of `StockService`, with the rules decided by the
team: an optional category (its subcategories included), keywords looked for in the item description,
property conditions with an operator (= < > <= >=, anything else is a clear error); only the items
IN_STOCK, RESERVED and AT_CONSIGNMENT are found (LEFT excluded); no criterion gives every item still
present. One test per rule plus the edge cases (blank keyword, missing property, wrong operator,
unknown category). An unclear rule is not guessed: `TODO(question)` in the code. Rules from
`docs/source/sequence_4.mmd` and `activity_1_session.mmd`.

**Rules implemented (decided by the team)**
- Category optional; searching a category includes its subcategories at any depth (one query per level;
  a cycle of categories does not loop, see question 2 of Step 1).
- Keywords looked for in the description, case ignored. A blank keyword (`""`, spaces) is no keyword.
- Property conditions with = < > <= >=; any other operator raises `InvalidSearchCriteria` whose message
  lists the allowed ones.
- Only IN_STOCK, RESERVED and AT_CONSIGNMENT items; LEFT items are never found.
- No criterion (`None` or `{}`) gives every item still present.
- Results sorted by category then reference (sequence 4).

**Behaviour chosen where the rules say nothing (each one is a `TODO(question)`, see below)**
- `criteria` is a dictionary with three optional keys `category` (a Category or its id), `keywords`
  (text), `properties` (list of `(name, operator, value)`); an unknown key is an error.
- Every keyword must appear (AND).
- An unknown category is an error.
- < > <= >= need a number as value (otherwise an error); an item whose value is not a number does not match.
- Only real numbers are numbers: `"120"` stored as text is not compared with 100.
- `=` on text is exact (case counts); `True` is not equal to `1`.
- Property names are matched exactly; an item without the property does not match (no error).
- Every criterion is checked before searching; searching changes nothing.

**Additions outside the reference (to check)**
- Exception `InvalidSearchCriteria` (a `ValueError`) in `app/exceptions.py`.
- Category, keywords and status are filtered by the database; the property conditions are checked in
  Python on those results (the JSON comparisons of SQLite, MySQL and PostgreSQL differ).
- Tests named `test_pending_question_...` pin today's behaviour of an open question; change them with
  the answer.

**Not done on purpose:** `details(item_ref)` of sequence 4 (`StockService.get_item` and `Item.history`
already give the item and its history); marking the results "can be taken back" / "reserved" (the item
status says it; that is the page's job); the web page; the Gherkin feature "Search the stock" (US21),
whose text is in Notion and was not shared for this step.

**Open questions (`TODO(question)` in the code)**
1. Shape of the criteria: dictionary `category` / `keywords` / `properties` as above. OK?
2. Keywords: must every word appear (current) or is one of them enough?
3. Unknown category: an error (current) or an empty result?
4. < > <= >= with a value that is not a number: an error (current) or an alphabetical comparison?
5. A number stored as text ("120", "1,5" with a decimal comma): count it as a number? Not today. The web
   forms will send text, so either the forms convert it or the search does.
6. `=` on text: exact (current) or ignoring case?
7. Property names: exact (current), or "width" = "Width"? Is there a fixed list of property names
   (and units: sequence 4 says "width > 1 m")?
8. Performance (< 2 seconds): measure on the real data volume?

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; 526 tests green + 2 skipped
(the two concurrency tests, SQLite); 66 tests in `tests/test_step07_search.py`; `search_service.py`
100 percent covered.
