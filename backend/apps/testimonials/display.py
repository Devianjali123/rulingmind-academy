"""How a testimonial would be shown (the preview), following the name the
person chose (decision T4). Used by the Admin Console preview now and by the
public read API in Stage 2D. Never shows the consent record."""

from __future__ import annotations

from .models import NameDisplay, PersonRole


def display_name(person_name: str, name_display: str, display_label: str) -> str:
    parts = (person_name or "").split()
    if name_display == NameDisplay.ANONYMOUS:
        return (display_label or "").strip()
    if not parts:
        return ""
    if name_display == NameDisplay.FULL_NAME:
        return " ".join(parts)
    if name_display == NameDisplay.FIRST_NAME_INITIAL:
        if len(parts) == 1:
            return parts[0]
        return f"{parts[0]} {parts[-1][0].upper()}."
    if name_display == NameDisplay.INITIALS:
        return " ".join(f"{part[0].upper()}." for part in parts)
    return ""


def caption(person_role: str, class_number: int | None, programme_name: str = "") -> str:
    """e.g. "Student, Class 9" or "Parent or guardian, Foundation"."""
    bits = []
    if person_role in PersonRole.values:
        bits.append(PersonRole(person_role).label)
    if class_number:
        bits.append(f"Class {class_number}")
    if programme_name:
        bits.append(programme_name)
    return ", ".join(bits)


def preview(
    *,
    person_name: str,
    name_display: str,
    display_label: str,
    person_role: str,
    class_number: int | None,
    programme_name: str,
    text: str,
) -> dict:
    return {
        "displayName": display_name(person_name, name_display, display_label),
        "caption": caption(person_role, class_number, programme_name),
        "text": text,
    }
