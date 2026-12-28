"""Every cleaning rule in one place: what it does to a row, and why.

`action` says what happens: "rejected" and "removed" rows leave the dataset,
"changed" rows stay with a correction, "noted" rows stay untouched.
"""

from typing import NamedTuple


class Rule(NamedTuple):
    action: str
    why: str


RULES: dict[str, Rule] = {
    # Rows that leave the dataset
    "malformed_line": Rule("rejected", "The line does not have the same columns as the header, so no value can be trusted."),
    "missing_required": Rule("rejected", "A value the row cannot live without is blank (patient, date, code or result)."),
    "impossible_date": Rule("rejected", "The date does not exist, is not written YYYY-MM-DD, or lies in the future."),
    "before_birth": Rule("rejected", "The event is dated before the patient was born."),
    "unknown_patient": Rule("rejected", "The patient is not in patients.csv (or was rejected there), so the row belongs to nobody we know."),
    "conflicting_patient": Rule("rejected", "This patient ID was already used by an earlier, different row."),
    "identity_in_text": Rule("rejected", "A real name, address or ID number is hidden in a medical text field."),
    "not_a_number": Rule("rejected", "A numeric result is not a finite number."),
    "impossible_value": Rule("rejected", "The result is outside what a human body can produce."),
    "missing_unit": Rule("rejected", "The result has no unit, so its meaning would be a guess."),
    "unknown_unit": Rule("rejected", "The unit is unknown for this test and has no safe conversion."),
    "exact_duplicate": Rule("removed", "Every column is identical to an earlier row. The first copy is kept."),
    # Rows that stay, with a correction
    "unit_converted": Rule("changed", "The unit is known but different, so the value was converted to the standard unit."),
    "unit_label_corrected": Rule("changed", "The value is impossible with the written unit and normal with the other one: the label was wrong."),
    "unit_spelling": Rule("changed", "Same unit written differently. Only the spelling changed."),
    "bad_end_date_blanked": Rule("changed", "The end date is unreadable or earlier than the start. The start is still valid, so only the end is blanked."),
    "drug_name_filled": Rule("changed", "The drug name was blank but its RxNorm code is named elsewhere in the file."),
    "rare_text_withheld": Rule("changed", "A text result shared by fewer than 10 patients could identify one of them, so the text is hidden."),
    "birth_date_withheld": Rule("changed", "Patients aged 90 or over are rare enough to be recognised, so their birth date is hidden."),
    "rare_race_grouped": Rule("changed", "Fewer than 10 patients share this value, so it is grouped under 'other'."),
    "time_removed": Rule("changed", "Timestamps became calendar dates. The time of day repeats for each patient and works like a fingerprint."),
    "generic_drug_name": Rule("changed", "Brand, dose, salt and packaging were removed to keep the generic ingredients."),
    # Rows kept as they are, but worth knowing about
    "after_death": Rule("noted", "Dated after the death date (death certificates, for instance). Kept because the event is real."),
    "look_alike": Rule("noted", "Same patient, drug and dates as another row but a different visit or cost. Kept: patients are counted once anyway."),
    "blank_end_date": Rule("noted", "No end date means the condition or treatment is still active. This is normal."),
    "blank_visit": Rule("noted", "Yearly quality-of-life scores have no visit. This is normal."),
}
