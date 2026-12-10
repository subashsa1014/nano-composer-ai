from app.tenant_store import TenantStore
import pytest


XML = '<article><front><article-meta><title-group><article-title>A</article-title></title-group></article-meta></front></article>'


def test_tenant_creation_membership_and_document_isolation(tmp_path):
    store = TenantStore(str(tmp_path / 'db.sqlite'))
    tenant = store.create_tenant('University Press', 'university-press', 'owner-1')

    assert tenant['slug'] == 'university-press'
    assert store.member_role(tenant['id'], 'owner-1') == 'owner'

    store.add_member(tenant['id'], 'editor-1', 'editor')
    document = store.create_document(tenant['id'], 'project-1', 'Article A', XML, 'editor-1')

    assert document['tenant_id'] == tenant['id']
    assert store.get_document(tenant['id'], document['id']) is not None
    assert store.get_document('another-tenant', document['id']) is None


def test_cross_tenant_access_is_rejected(tmp_path):
    store = TenantStore(str(tmp_path / 'db.sqlite'))
    tenant = store.create_tenant('Alpha Publishing', 'alpha', 'owner-1')

    with pytest.raises(PermissionError):
        store.create_document(tenant['id'], 'project-1', 'Secret', XML, 'outsider')


def test_duplicate_tenant_slug_is_rejected(tmp_path):
    store = TenantStore(str(tmp_path / 'db.sqlite'))
    store.create_tenant('First', 'shared-slug', 'owner-1')

    with pytest.raises(ValueError):
        store.create_tenant('Second', 'shared-slug', 'owner-2')
