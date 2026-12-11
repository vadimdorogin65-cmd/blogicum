from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_safe

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post


POSTS_PER_PAGE = 10


def published_posts():
    return Q(
        is_published=True,
        category__is_published=True,
        pub_date__lte=timezone.now(),
    )


def with_related_fields(posts):
    return posts.select_related('author', 'category', 'location')


def post_page(request, posts):
    posts = (
        with_related_fields(posts)
        .annotate(comment_count=Count('comments'))
        .order_by('-pub_date', '-pk')
    )
    return Paginator(posts, POSTS_PER_PAGE).get_page(request.GET.get('page'))


def visible_post_or_404(request, post_id):
    posts = with_related_fields(Post.objects.all())
    return get_object_or_404(
        posts, published_posts() | Q(author_id=request.user.pk), pk=post_id,
    )


def render_post_detail(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


@require_safe
def index(request):
    return render(request, 'blog/index.html', {
        'page_obj': post_page(request, Post.objects.filter(published_posts())),
    })


@require_safe
def category_posts(request, category_slug):
    if not category_slug:
        raise Http404
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True,
    )
    posts = Post.objects.filter(published_posts(), category=category)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': post_page(request, posts),
    })


@require_safe
def profile(request, username):
    profile_user = get_object_or_404(get_user_model(), username=username)
    posts = Post.objects.filter(author=profile_user)
    if request.user != profile_user:
        posts = posts.filter(published_posts())
    return render(request, 'blog/profile.html', {
        'profile': profile_user,
        'page_obj': post_page(request, posts),
    })


@login_required
def edit_profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            return redirect('blog:profile', username=user.username)
    else:
        form = ProfileForm(instance=request.user)
    return render(request, 'blog/user.html', {'form': form})


@require_safe
def post_detail(request, post_id):
    post = visible_post_or_404(request, post_id)
    return render_post_detail(request, post, CommentForm())


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect('blog:profile', username=request.user.username)
    else:
        form = PostForm()
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post_id)
    else:
        form = PostForm(instance=post)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = visible_post_or_404(request, post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    post = visible_post_or_404(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render_post_detail(request, post, form)


@login_required
def edit_comment(request, post_id, comment_id):
    post = visible_post_or_404(request, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect('blog:post_detail', post_id=post_id)
    else:
        form = CommentForm(instance=comment)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    post = visible_post_or_404(request, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
