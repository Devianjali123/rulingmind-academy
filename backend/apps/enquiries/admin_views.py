"""Admin API for enquiries (Stage 4B-2): read-only.

GET  /api/admin/enquiries/overview/        summary counts and the staff list
GET  /api/admin/enquiries/?form=&status=&assigned=&duplicates=&from=&to=&sort=&page=
                                           the list, filters only (no search)
POST /api/admin/enquiries/search/          the list with the same filters plus
                                           ``q``, all in the JSON body, so a
                                           search term never appears in an
                                           address, a log line or history
GET  /api/admin/enquiries/<reference>/     one enquiry with notes and history;
                                           every view is audited

Changes (Stage 4B-3; JSON body, CSRF; ``enquiries.change_submission`` too).
Each returns the updated enquiry, like the detail (not audited as a view):
POST <reference>/status/     {"status", "lockVersion"}
POST <reference>/assignee/   {"assignee": staff id or null, "lockVersion"}
POST <reference>/notes/      {"body"}  (add-only; 201)
POST <reference>/duplicate/  {"duplicateOf": reference or null, "lockVersion"}
A stale lockVersion gives 409 edit_conflict with the current number.

Privacy requests (Stage 4B-4; owner decisions P1-P10):
POST <reference>/privacy-requests/                  record (201, unverified)
POST <reference>/privacy-requests/<id>/verify/      {"method"}
POST <reference>/privacy-requests/<id>/decline/     {"reason"}
POST <reference>/privacy-requests/<id>/apply/       {"changes", "lockVersion"};
                                                    a different person from
                                                    the verifier
There is no endpoint that edits or deletes a note, a history entry or an
enquiry.

Every endpoint needs a full Admin Console sign-in with MFA and the
``enquiries.view_submission`` permission (Super Admin, Enquiry Manager);
everyone else gets 403 and the refusal is audited. Nothing is logged.
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response

from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView
from apps.adminconsole.permissions import Denied
from apps.audit import actions
from apps.audit.service import record

from . import admin_actions, admin_api, admin_privacy


class _EnquiryView(AdminAPIView):
    required_perm = roles.VIEW_ENQUIRIES


class EnquiryOverviewView(_EnquiryView):
    def get(self, request):
        return Response(admin_api.overview_payload(request.user))


class EnquiryListView(_EnquiryView):
    def get(self, request):
        params = {key: request.query_params.get(key) for key in request.query_params}
        query = admin_api.parse_query(params, user=request.user, allow_search=False)
        return Response(admin_api.list_payload(query))


class EnquirySearchView(_EnquiryView):
    """A read made as POST only so the search term travels in the body."""

    def post(self, request):
        query = admin_api.parse_query(self.body(), user=request.user, allow_search=True)
        return Response(admin_api.list_payload(query))


class EnquiryDetailView(_EnquiryView):
    def get(self, request, reference: str):
        submission = admin_api.get_by_reference(reference)
        body = admin_api.detail_payload(submission)
        # The reference only: no field values, no address (decision E11).
        record(actions.ENQUIRY_VIEWED, request=request, target=submission)
        return Response(body)


class _EnquiryChange(_EnquiryView):
    """Changing needs both permissions (Super Admin, Enquiry Manager)."""

    required_perm = roles.CHANGE_ENQUIRIES
    action = None
    created = False

    def post(self, request, reference: str):
        if not request.user.has_perm(roles.VIEW_ENQUIRIES):
            raise Denied("forbidden")
        body = type(self).action(request, reference, self.body())
        return Response(body, status=status.HTTP_201_CREATED if self.created else 200)


class EnquiryStatusView(_EnquiryChange):
    action = staticmethod(admin_actions.change_status)


class EnquiryAssigneeView(_EnquiryChange):
    action = staticmethod(admin_actions.change_assignee)


class EnquiryNoteView(_EnquiryChange):
    action = staticmethod(admin_actions.add_note)
    created = True


class EnquiryDuplicateView(_EnquiryChange):
    action = staticmethod(admin_actions.change_duplicate)


# --- privacy requests (Stage 4B-4) ----------------------------------------------------------


class PrivacyRequestView(_EnquiryChange):
    action = staticmethod(admin_privacy.record_request)
    created = True


class _PrivacyStep(_EnquiryView):
    required_perm = roles.CHANGE_ENQUIRIES
    step = None

    def post(self, request, reference: str, request_id: int):
        if not request.user.has_perm(roles.VIEW_ENQUIRIES):
            raise Denied("forbidden")
        return Response(type(self).step(request, reference, request_id, self.body()))


class PrivacyVerifyView(_PrivacyStep):
    step = staticmethod(admin_privacy.verify_request)


class PrivacyDeclineView(_PrivacyStep):
    step = staticmethod(admin_privacy.decline_request)


class PrivacyApplyView(_PrivacyStep):
    step = staticmethod(admin_privacy.apply_correction)
