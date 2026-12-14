import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import Client, TestCase, override_settings
from django.urls import include, path, reverse
from django.utils import timezone

from .models import Category, Comment, Post


def fail(request):
    raise RuntimeError('Internal error must not appear on the error page')


urlpatterns = [
    path('error/', fail),
    path('', include('blogicum.urls')),
]
handler500 = 'pages.views.server_error'


class WorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = 'Local-test-password-94'
        cls.user = get_user_model().objects.create_user(
            username='author', email='author@example.com',
            password=cls.password,
        )
        cls.other = get_user_model().objects.create_user(username='other')
        cls.category = Category.objects.create(
            title='Category', slug='category', description='Description',
        )
        cls.post = Post.objects.create(
            title='Publication', text='Text', author=cls.user,
            category=cls.category, pub_date=timezone.now(),
        )

    def test_registration_login_and_logout(self):
        response = self.client.post(reverse('registration'), {
            'username': 'newuser',
            'password1': self.password,
            'password2': self.password,
        })
        self.assertRedirects(response, reverse('login'))
        user = get_user_model().objects.get(username='newuser')
        self.assertTrue(user.check_password(self.password))
        response = self.client.post(reverse('login'), {
            'username': user.username, 'password': self.password,
        })
        self.assertRedirects(response, reverse('blog:index'))
        self.assertIn('_auth_user_id', self.client.session)
        self.assertEqual(self.client.post(reverse('logout')).status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_password_change_keeps_session(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('password_change'), {
            'old_password': self.password,
            'new_password1': 'Changed-test-password-73',
            'new_password2': 'Changed-test-password-73',
        })
        self.assertRedirects(response, reverse('password_change_done'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Changed-test-password-73'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_password_reset_writes_email_and_resets_password(self):
        with TemporaryDirectory() as email_dir, override_settings(
            EMAIL_BACKEND='django.core.mail.backends.filebased.EmailBackend',
            EMAIL_FILE_PATH=email_dir,
        ):
            response = self.client.post(reverse('password_reset'), {
                'email': self.user.email,
            })
            self.assertRedirects(response, reverse('password_reset_done'))
            emails = list(Path(email_dir).glob('*.log'))
            self.assertEqual(len(emails), 1)
            email = emails[0].read_text(encoding='utf-8')
            reset_path = re.search(r'/auth/reset/[^\s]+/', email).group()
            response = self.client.get(reset_path)
            self.assertEqual(response.status_code, 302)
            response = self.client.post(response.url, {
                'new_password1': 'Reset-test-password-28',
                'new_password2': 'Reset-test-password-28',
            })
            self.assertRedirects(response, reverse('password_reset_complete'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Reset-test-password-28'))

    def test_deleted_category_keeps_post_accessible_to_author(self):
        self.category.delete()
        self.post.refresh_from_db()
        self.assertIsNone(self.post.category)
        post_url = reverse('blog:post_detail', args=(self.post.pk,))
        self.assertEqual(self.client.get(post_url).status_code, 404)
        self.client.force_login(self.user)
        profile_url = reverse('blog:profile', args=(self.user.username,))
        for url in (post_url, profile_url):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, self.post.title)
                self.assertContains(response, 'Без категории')
                self.assertNotContains(response, 'href="/category//"')

    def test_author_can_save_publish_and_unpublish_draft(self):
        self.client.force_login(self.user)
        create_url = reverse('blog:create_post')
        form = self.client.get(create_url).context['form']
        self.assertTrue(form['is_published'].value())
        data = {
            'title': 'Draft publication',
            'text': 'Draft text',
            'category': self.category.pk,
            'pub_date': timezone.now().isoformat(),
        }
        response = self.client.post(create_url, data)
        profile_url = reverse('blog:profile', args=(self.user.username,))
        self.assertRedirects(response, profile_url)
        draft = Post.objects.get(title=data['title'])
        self.assertFalse(draft.is_published)
        self.assertEqual(draft.author, self.user)

        post_url = reverse('blog:post_detail', args=(draft.pk,))
        edit_url = reverse('blog:edit_post', args=(draft.pk,))
        visitor = Client()
        for url in (post_url, profile_url):
            self.assertContains(self.client.get(url), draft.title)
        self.assertEqual(visitor.get(post_url).status_code, 404)
        self.assertNotContains(visitor.get(profile_url), draft.title)
        self.assertNotContains(visitor.get(reverse('blog:index')), draft.title)

        response = self.client.post(edit_url, {**data, 'is_published': 'on'})
        self.assertRedirects(response, post_url)
        draft.refresh_from_db()
        self.assertTrue(draft.is_published)
        self.assertContains(visitor.get(post_url), draft.title)
        self.assertContains(visitor.get(reverse('blog:index')), draft.title)
        self.assertContains(
            visitor.get(post_url), 'href="/category/category/"',
        )

        response = self.client.post(edit_url, data)
        self.assertRedirects(response, post_url)
        draft.refresh_from_db()
        self.assertFalse(draft.is_published)
        self.assertEqual(visitor.get(post_url).status_code, 404)
        self.assertNotContains(visitor.get(reverse('blog:index')), draft.title)

    def test_other_user_cannot_change_publication_status(self):
        self.client.force_login(self.other)
        edit_url = reverse('blog:edit_post', args=(self.post.pk,))
        for status in (True, False):
            with self.subTest(is_published=status):
                self.post.is_published = status
                self.post.save()
                data = {
                    'title': self.post.title,
                    'text': self.post.text,
                    'category': self.category.pk,
                    'pub_date': self.post.pub_date.isoformat(),
                }
                if not status:
                    data['is_published'] = 'on'
                response = self.client.post(edit_url, data)
                self.assertEqual(response.status_code, 302)
                self.post.refresh_from_db()
                self.assertEqual(self.post.is_published, status)

    def test_comment_cannot_be_changed_through_another_posts_url(self):
        comment = Comment.objects.create(
            post=self.post, author=self.user, text='Original comment',
        )
        second_post = Post.objects.create(
            title='Second publication', text='Text', author=self.other,
            category=self.category, pub_date=timezone.now(),
        )
        self.client.force_login(self.user)
        for name in ('edit_comment', 'delete_comment'):
            with self.subTest(action=name):
                url = reverse('blog:' + name, args=(
                    second_post.pk, comment.pk,
                ))
                self.assertEqual(self.client.get(url).status_code, 404)
                response = self.client.post(url, {'text': 'Changed comment'})
                self.assertEqual(response.status_code, 404)
                comment.refresh_from_db()
                self.assertEqual(comment.text, 'Original comment')

    def test_user_content_is_escaped(self):
        self.post.text = '<script>alert("post")</script>'
        self.post.save()
        Comment.objects.create(
            post=self.post, author=self.other,
            text='<script>alert("comment")</script>',
        )
        response = self.client.get(reverse(
            'blog:post_detail', args=(self.post.pk,),
        ))
        self.assertContains(response, '&lt;script&gt;', count=2)
        self.assertNotContains(response, '<script>alert(')

    def test_csrf_failure_uses_custom_template(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post(reverse('blog:create_post'), {})
        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, 'pages/403csrf.html')

    @override_settings(DEBUG=False)
    def test_unknown_url_uses_custom_template(self):
        response = self.client.get('/this-page-does-not-exist/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, 'pages/404.html')

    @override_settings(DEBUG=False, ROOT_URLCONF=__name__)
    def test_server_error_uses_custom_template(self):
        client = Client(raise_request_exception=False)
        response = client.get('/error/')
        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, 'pages/500.html')
        self.assertNotContains(response, 'Internal error', status_code=500)

    def test_admin_translation_and_static_assets(self):
        self.assertEqual(apps.get_app_config('blog').verbose_name, 'Блог')
        for asset in ('css/bootstrap.min.css', 'img/logo.png'):
            with self.subTest(asset=asset):
                self.assertIsNotNone(finders.find(asset))
