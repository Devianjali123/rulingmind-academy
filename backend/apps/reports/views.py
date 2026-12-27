"""Reports and analytics (Stage R-1): read-only calculations.

GET /api/admin/reports/          the reports this person may open
GET /api/admin/reports/<key>/    one report, with the filters it applied
POST /api/admin/reports/<key>/export/   {"format": "csv" | "print"} (Stage R-5)

Every request needs an Admin Console session with MFA (as everywhere). Each
report needs the permissions of the screens its data comes from, checked here
on the server. R9 (testimonials and consent) came with Stage 5-6; an enquiry
report does not exist yet. Nothing here writes to the database, except the audit
entry for a refused request, as on every Admin API endpoint.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView, ApiError
from apps.adminconsole.permissions import Denied
from apps.audit import actions
from apps.audit.service import record

from . import academic, activity, export, filters, media, publishing
from . import testimonials as testimonial_report


@dataclass(frozen=True)
class Report:
    key: str
    title: str
    description: str
    perms: tuple[str, ...]
    build: Callable
    options: dict = field(default_factory=dict)


REPORTS = {
    report.key: report
    for report in (
        Report(
            "academic-completeness",
            "Academic completeness by class",
            "What has been entered for each class from 6 to 12, and what is not entered yet.",
            (roles.VIEW_ACADEMICS, roles.VIEW_CMS),
            academic.completeness,
            {"academic": True, "statuses": academic.ITEM_STATES},
        ),
        Report(
            "class-offer",
            "Subjects, boards and combinations by class",
            "The boards, subjects and board-and-subject combinations of each class.",
            (roles.VIEW_ACADEMICS,),
            academic.class_offer,
            {"academic": True, "statuses": academic.OFFER_STATES},
        ),
        Report(
            "programmes-courses",
            "Programmes and courses",
            "Each programme with its classes, and each course with what it covers.",
            (roles.VIEW_ACADEMICS,),
            academic.programmes_courses,
            {"academic": True, "statuses": academic.COURSE_STATES},
        ),
        Report(
            "batches-fees",
            "Batches and fees",
            "Batches and fees, and whether each one is published or approved.",
            (roles.VIEW_ACADEMICS,),
            academic.batches_fees,
            {"academic": True, "statuses": academic.BATCH_FEE_STATES},
        ),
        Report(
            "publishing",
            "Publishing and review",
            "The state of every page and site-wide setting, and the review activity.",
            (roles.VIEW_CMS,),
            publishing.publishing,
            {
                "dates": True,
                "academic": True,
                "statuses": publishing.PAGE_STATES,
                "kinds": publishing.KINDS,
            },
        ),
        Report(
            "media",
            "Media usage",
            "Which images are used, unused or in the recycle bin, and the space they take.",
            (roles.VIEW_CMS,),
            media.media,
            {"statuses": media.STATES},
        ),
        Report(
            "testimonials-consent",
            "Testimonials and consent",
            "Counts of testimonials by status, consent, review reminders, possible claims, "
            "photos and what publishing still needs. No names, wording or consent details.",
            (roles.VIEW_TESTIMONIALS,),
            testimonial_report.testimonials,
            {"statuses": testimonial_report.STATES},
        ),
        Report(
            "admin-activity",
            "Admin activity",
            "What was done in the Admin Console. A Super Admin sees everyone's activity; "
            "others see their own.",
            (),
            activity.activity,
            {"dates": True, "statuses": activity.OUTCOMES},
        ),
    )
}


def allowed(user, report: Report) -> bool:
    return all(user.has_perm(perm) for perm in report.perms)


class ReportListView(AdminAPIView):
    def get(self, request):
        return Response(
            {
                "results": [
                    {"key": r.key, "title": r.title, "description": r.description}
                    for r in REPORTS.values()
                    if allowed(request.user, r)
                ]
            }
        )


def _open(request, key) -> Report:
    report = REPORTS.get(key)
    if report is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "not_found", "Not found.")
    if not allowed(request.user, report):
        raise Denied("forbidden")
    return report


def _answer(request, report: Report, **build) -> dict:
    people = report.key == "admin-activity" and activity.sees_everyone(request.user)
    found = filters.read(
        request.query_params,
        **report.options,
        people=people,
        roles_by_key=roles.ROLES_BY_KEY if people else (),
    )
    return {
        "key": report.key,
        "title": report.title,
        "generatedAt": timezone.now().isoformat(),
        "filters": found.applied,
        **report.build(request, found, **build),
    }


class ReportView(AdminAPIView):
    def get(self, request, key):
        return Response(_answer(request, _open(request, key)))


FORMATS = {"csv": actions.REPORT_EXPORTED, "print": actions.REPORT_PRINTED}


class ReportExportView(AdminAPIView):
    """A report as a CSV file, or as the table of the print view (Stage R-5).

    Only a Super Admin or a Publisher may export, and only reports their role
    may open; the admin activity report holds everyone's events only for a
    Super Admin. Every export is recorded in the audit log with the person,
    the report, the format, the names of the filters used and the number of
    rows: never the filter values, the contents or an IP address.
    """

    def post(self, request, key):
        report = _open(request, key)
        kind = request.data.get("format") if isinstance(request.data, dict) else None
        if kind not in FORMATS:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "invalid", "Choose CSV or print.")
        audit = {
            "request": request,
            "target_type": "report",
            "target_id": report.key,
            "target_label": report.title,
        }
        if not roles.can_export_reports(request.user):
            record(FORMATS[kind], outcome="denied", reason="export_not_allowed", **audit)
            raise Denied("export_not_allowed", "Your role cannot export reports.")
        whole = report.key in ("media", "testimonials-consent")
        answer = _answer(request, report, **({"everything": True} if whole else {}))
        names = [f"filter:{name}" for name in answer["filters"]]
        try:
            head, rows = export.table(report.key, answer)
        except export.TooManyRows as refused:
            record(
                FORMATS[kind],
                outcome="failure",
                reason="too_many_rows",
                changed_fields=[*names, f"rows:{refused.rows}"],
                **audit,
            )
            raise ApiError(
                status.HTTP_400_BAD_REQUEST,
                "too_many_rows",
                f"This export would have {refused.rows:,} rows; the most is "
                f"{export.MAX_ROWS:,}. Narrow the filters and try again.",
                rows=refused.rows,
                limit=export.MAX_ROWS,
            ) from None
        record(FORMATS[kind], reason=kind, changed_fields=[*names, f"rows:{len(rows)}"], **audit)
        if kind == "csv":
            day = timezone.localdate().isoformat()
            response = HttpResponse(
                export.csv_bytes(head, rows), content_type="text/csv; charset=utf-8"
            )
            response["Content-Disposition"] = (
                f'attachment; filename="rulingmind-{report.key}-{day}.csv"'
            )
            response["X-Report-Rows"] = str(len(rows))
            response["Cache-Control"] = "no-store"
            return response
        return Response(
            {
                "key": report.key,
                "title": report.title,
                "description": report.description,
                "generatedAt": answer["generatedAt"],
                "filters": answer["filters"],
                "filterWords": export.filter_words(answer["filters"], report.key),
                "scope": answer.get("scope"),
                "head": head,
                "rows": rows,
                "rowCount": len(rows),
                "limit": export.MAX_ROWS,
            }
        )
