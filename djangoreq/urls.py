from django.http import HttpResponse
from django.template import Context, Template
from django.urls import path

from bench.models import Article

LIST_TEMPLATE = Template("{% for a in articles %}{{ a.title }} — {{ a.author.name }}\n{% endfor %}")


def naive(request):
    """One query for the articles, then one per author. The classic N+1."""
    articles = Article.objects.all()[:50]
    return HttpResponse(LIST_TEMPLATE.render(Context({"articles": articles})))


def joined(request):
    """One query. Same output."""
    articles = Article.objects.select_related("author").all()[:50]
    return HttpResponse(LIST_TEMPLATE.render(Context({"articles": articles})))


def naive_str(request):
    """The same N+1, rendered without the template engine.

    Here to answer the obvious objection to the N+1 row: that the template
    engine is what issued the extra queries. It is not — the descriptor on the
    ForeignKey is, and it fires wherever the attribute is first touched.
    """
    articles = Article.objects.all()[:50]
    return HttpResponse("".join(f"{a.title} — {a.author.name}\n" for a in articles))


def empty(request):
    """Nothing but the request/response cycle itself."""
    return HttpResponse("")


urlpatterns = [
    path("naive/", naive),
    path("naive-str/", naive_str),
    path("joined/", joined),
    path("empty/", empty),
]
