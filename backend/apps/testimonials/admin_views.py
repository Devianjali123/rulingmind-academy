"""Admin API for testimonials (Stage 5-2). All under /api/admin/testimonials/.

GET  overview/                       counts, choices, the user's permissions
GET  ?status=&role=&class=&programme=&consent=&minor=&review=&sort=&page=
                                     the list, filters only (no search)
POST search/                         the same filters plus ``q`` in the body,
                                     so a search term never appears in an
                                     address or a log line
POST create/                         a new draft (201)
POST preview/                        how it would look, nothing saved
GET  <reference>/                    one testimonial
GET  <reference>/history/            its add-only history
POST <reference>/edit/               {fields..., lockVersion, wording approval}
POST <reference>/submit/             Draft or Unpublished → In review
POST <reference>/return/             In review → Draft
POST <reference>/publish/            In review → Published (a second person)
POST <reference>/unpublish/          Published → Unpublished (one person)
POST <reference>/archive/            → Archived (not from Published)
POST <reference>/restore/            Archived → Draft (not after withdrawal)
POST <reference>/withdraw-consent/   → Archived, consent withdrawn (T6)
POST <reference>/history/<n>/restore/  bring back an earlier version

Every endpoint needs a full Admin Console sign-in with MFA and
``testimonials.view_testimonial``; changes need the further permission named
in ``workflow``. Refusals are 403 and audited. There is no endpoint that
deletes a testimonial or a history entry, and nothing here is public.
"""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response

from apps.accounts import roles
from apps.adminconsole.api import AdminAPIView

from . import admin_api, workflow


class _TestimonialView(AdminAPIView):
    required_perm = roles.VIEW_TESTIMONIALS


class OverviewView(_TestimonialView):
    def get(self, request):
        return Response(admin_api.overview_payload(request.user))


class ListView(_TestimonialView):
    def get(self, request):
        params = {key: request.query_params.get(key) for key in request.query_params}
        return Response(admin_api.list_payload(admin_api.parse_query(params, allow_search=False)))


class SearchView(_TestimonialView):
    """A read made as POST only so the search term travels in the body."""

    def post(self, request):
        return Response(
            admin_api.list_payload(admin_api.parse_query(self.body(), allow_search=True))
        )


class CreateView(_TestimonialView):
    def post(self, request):
        return Response(workflow.create(request, self.body()), status=status.HTTP_201_CREATED)


class PreviewView(_TestimonialView):
    def post(self, request):
        return Response(workflow.preview(request, self.body()))


class DetailView(_TestimonialView):
    def get(self, request, reference: str):
        t = admin_api.get_by_reference(reference)
        return Response(admin_api.detail_payload(t, request.user))


class HistoryView(_TestimonialView):
    def get(self, request, reference: str):
        t = admin_api.get_by_reference(reference)
        return Response(admin_api.history_payload(t, request.user))


class _Change(_TestimonialView):
    action = None

    def post(self, request, reference: str):
        return Response(type(self).action(request, reference, self.body()))


class EditView(_Change):
    action = staticmethod(workflow.edit)


class SubmitView(_Change):
    action = staticmethod(workflow.submit)


class ReturnView(_Change):
    action = staticmethod(workflow.return_to_draft)


class PublishView(_Change):
    action = staticmethod(workflow.publish)


class UnpublishView(_Change):
    action = staticmethod(workflow.unpublish)


class ArchiveView(_Change):
    action = staticmethod(workflow.archive)


class RestoreView(_Change):
    action = staticmethod(workflow.restore)


class WithdrawConsentView(_Change):
    action = staticmethod(workflow.withdraw_consent)


class RestoreRevisionView(_TestimonialView):
    def post(self, request, reference: str, number: int):
        return Response(workflow.restore_revision(request, reference, number, self.body()))
