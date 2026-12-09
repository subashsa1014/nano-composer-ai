from app.project_store import ProjectStore
import pytest

XML = '<article><front><article-meta><title-group><article-title>A</article-title></title-group></article-meta></front></article>'


def test_document_revisions_and_compare_and_swap(tmp_path):
    store = ProjectStore(str(tmp_path / 'db.sqlite'))
    doc = store.create_document('p1', 'A', XML, 'author')
    updated = store.update_document(doc['id'], 1, XML.replace('>A<', '>B<'), 'author')
    assert updated['version'] == 2
    assert len(store.revisions(doc['id'])) == 2
    with pytest.raises(ValueError):
        store.update_document(doc['id'], 1, XML, 'author')


def test_approval_workflow_and_audit(tmp_path):
    store = ProjectStore(str(tmp_path / 'db.sqlite'))
    doc = store.create_document('p1', 'A', XML)
    assert store.transition(doc['id'], 'submit', 'author')['state'] == 'in_review'
    assert store.transition(doc['id'], 'approve', 'editor', 'Looks good')['state'] == 'approved'
    assert len(store.history(doc['id'])) == 3


def test_illegal_transition_is_rejected(tmp_path):
    store = ProjectStore(str(tmp_path / 'db.sqlite'))
    doc = store.create_document('p1', 'A', XML)
    with pytest.raises(ValueError):
        store.transition(doc['id'], 'approve', 'editor')
