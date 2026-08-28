from django.db import models


class Author(models.Model):
    name = models.CharField(max_length=80)


class Article(models.Model):
    title = models.CharField(max_length=160)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="articles")
