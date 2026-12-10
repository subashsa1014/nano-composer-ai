from app.project_store import ProjectStore, VALID_ROLES
import pytest

XML = '<article><front><article-meta><title-group><article-title>A</article-title></title-group></article-meta></front></article>'


def test_enterprise_users_roles_and_permissions(tmp_path):
    store = ProjectStore(str(tmp_path / 'db.sqlite'))
    editor = store.create_user('editor1', 'strong-password', 'editor')
    author = store.create_user('author1', 'strong-password', 'author')
    assert editor['role'] == 'editor'
    assert store.authenticate('editor1', 'strong-password')['username'] == 'editor1'
    assert store.authenticate('editor1', 'wrong-password') is None
    assert store.check_permission('editor1', 'workflow.transition')
    assert not store.check_permission('author1', 'workflow.transition')


def test_comments_and_change_tracking(tmp_path):
    store = ProjectStore(str(tmp_path / 'db.sqlite'))
    doc = store.create_document('p1', 'A', XML, 'author')
    updated = store.update_document(doc['id'], 1, XML.replace('>A<', '>B<'), 'author', 'Changed article title')
    comment = store.add_comment(doc['id'], 'proofreader', 'Verify title')
    assert updated['version'] == 2
    assert store.change_history(doc['id'])[0]['summary'] == 'Changed article title'
    assert store.resolve_comment(comment['id'], 'editor')['resolved'] == 1


def test_duplicate_user_and_invalid_role(tmp_path):
    store = ProjectStore(str(tmp_path / 'db.sqlite'))
    store.create_user('same-user', 'strong-password', 'author')
    with pytest.raises(ValueError):
        store.create_user('same-user', 'other-password', 'author')
    with pytest.raises(ValueError):
        store.create_user('bad-role', 'strong-password', 'superuser')
