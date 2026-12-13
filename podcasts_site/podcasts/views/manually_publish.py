from django.http.response import HttpResponse
from django.template import loader

from podcasts.views.showing_videos import showing_videos


def index(request):
    return HttpResponse(
        loader.get_template('podcasts/manually_publish.html')
        .render(showing_videos(request), request)
    )