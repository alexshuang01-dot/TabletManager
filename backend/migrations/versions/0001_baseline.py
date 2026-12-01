"""baseline: v0.3 全部表结构

Revision ID: 0001
Revises: 
Create Date: 2026-12-01 09:12:49.378895

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def upgrade() -> None:
    # 基线迁移：v0.1~v0.3 期间用 create_all 建过表的数据库没有 alembic_version，
    # 这里只创建缺失的表，已存在的表跳过，从而把老库平滑接入迁移体系。
    if not _has_table('employees'):
        op.create_table('employees',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=64), nullable=False),
        sa.Column('dingtalk_userid', sa.String(length=64), nullable=True),
        sa.Column('department', sa.String(length=128), nullable=True),
        sa.Column('role', sa.String(length=16), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dingtalk_userid')
        )
    if not _has_table('activities'):
        op.create_table('activities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('activity_date', sa.Date(), nullable=False),
        sa.Column('location', sa.String(length=255), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['created_by_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
    if not _has_table('devices'):
        op.create_table('devices',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=32), nullable=False),
        sa.Column('brand', sa.String(length=64), nullable=False),
        sa.Column('model', sa.String(length=64), nullable=False),
        sa.Column('color', sa.String(length=32), nullable=True),
        sa.Column('sn', sa.String(length=64), nullable=False),
        sa.Column('imei', sa.String(length=32), nullable=True),
        sa.Column('storage', sa.String(length=32), nullable=True),
        sa.Column('purchase_date', sa.Date(), nullable=True),
        sa.Column('purchase_price', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('accessories', sa.Text(), nullable=True),
        sa.Column('remark', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=True),
        sa.Column('holder_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['holder_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['owner_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('imei'),
        sa.UniqueConstraint('sn')
        )
        op.create_index(op.f('ix_devices_code'), 'devices', ['code'], unique=True)
        op.create_index(op.f('ix_devices_holder_id'), 'devices', ['holder_id'], unique=False)
        op.create_index(op.f('ix_devices_owner_id'), 'devices', ['owner_id'], unique=False)
        op.create_index(op.f('ix_devices_status'), 'devices', ['status'], unique=False)
    if not _has_table('system_settings'):
        op.create_table('system_settings',
        sa.Column('key', sa.String(length=64), nullable=False),
        sa.Column('value', sa.JSON(), nullable=False),
        sa.Column('updated_by_id', sa.Integer(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['updated_by_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('key')
        )
    if not _has_table('device_applications'):
        op.create_table('device_applications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('applicant_id', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('approver_id', sa.Integer(), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('approve_comment', sa.Text(), nullable=True),
        sa.Column('device_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['applicant_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['approver_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_device_applications_applicant_id'), 'device_applications', ['applicant_id'], unique=False)
        op.create_index(op.f('ix_device_applications_status'), 'device_applications', ['status'], unique=False)
    if not _has_table('device_transactions'):
        op.create_table('device_transactions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(length=32), nullable=False),
        sa.Column('from_status', sa.String(length=16), nullable=True),
        sa.Column('to_status', sa.String(length=16), nullable=False),
        sa.Column('from_holder_id', sa.Integer(), nullable=True),
        sa.Column('to_holder_id', sa.Integer(), nullable=True),
        sa.Column('operator_id', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
        sa.ForeignKeyConstraint(['from_holder_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['operator_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['to_holder_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_device_transactions_created_at'), 'device_transactions', ['created_at'], unique=False)
        op.create_index(op.f('ix_device_transactions_device_id'), 'device_transactions', ['device_id'], unique=False)
    if not _has_table('device_usage_reports'):
        op.create_table('device_usage_reports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('employee_id', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_device_usage_reports_created_at'), 'device_usage_reports', ['created_at'], unique=False)
        op.create_index(op.f('ix_device_usage_reports_device_id'), 'device_usage_reports', ['device_id'], unique=False)
        op.create_index(op.f('ix_device_usage_reports_employee_id'), 'device_usage_reports', ['employee_id'], unique=False)
    if not _has_table('idle_reports'):
        op.create_table('idle_reports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('employee_id', sa.Integer(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('reviewer_id', sa.Integer(), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('review_comment', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['reviewer_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_idle_reports_device_id'), 'idle_reports', ['device_id'], unique=False)
        op.create_index(op.f('ix_idle_reports_employee_id'), 'idle_reports', ['employee_id'], unique=False)
        op.create_index(op.f('ix_idle_reports_status'), 'idle_reports', ['status'], unique=False)
    if not _has_table('loan_requests'):
        op.create_table('loan_requests',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('applicant_id', sa.Integer(), nullable=False),
        sa.Column('activity_id', sa.Integer(), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('users', sa.String(length=255), nullable=True),
        sa.Column('remark', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('approver_id', sa.Integer(), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('approve_comment', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['activity_id'], ['activities.id'], ),
        sa.ForeignKeyConstraint(['applicant_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['approver_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_loan_requests_activity_id'), 'loan_requests', ['activity_id'], unique=False)
        op.create_index(op.f('ix_loan_requests_applicant_id'), 'loan_requests', ['applicant_id'], unique=False)
        op.create_index(op.f('ix_loan_requests_status'), 'loan_requests', ['status'], unique=False)
    if not _has_table('device_assignments'):
        op.create_table('device_assignments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('employee_id', sa.Integer(), nullable=False),
        sa.Column('application_id', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('assigned_by_id', sa.Integer(), nullable=False),
        sa.Column('signed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('return_reason', sa.Text(), nullable=True),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['application_id'], ['device_applications.id'], ),
        sa.ForeignKeyConstraint(['assigned_by_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
        sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_device_assignments_device_id'), 'device_assignments', ['device_id'], unique=False)
        op.create_index(op.f('ix_device_assignments_employee_id'), 'device_assignments', ['employee_id'], unique=False)
        op.create_index(op.f('ix_device_assignments_status'), 'device_assignments', ['status'], unique=False)
    if not _has_table('device_loans'):
        op.create_table('device_loans',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('request_id', sa.Integer(), nullable=False),
        sa.Column('device_id', sa.Integer(), nullable=False),
        sa.Column('borrower_id', sa.Integer(), nullable=False),
        sa.Column('original_owner_id', sa.Integer(), nullable=True),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('signed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['borrower_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
        sa.ForeignKeyConstraint(['original_owner_id'], ['employees.id'], ),
        sa.ForeignKeyConstraint(['request_id'], ['loan_requests.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_device_loans_borrower_id'), 'device_loans', ['borrower_id'], unique=False)
        op.create_index(op.f('ix_device_loans_device_id'), 'device_loans', ['device_id'], unique=False)
        op.create_index(op.f('ix_device_loans_request_id'), 'device_loans', ['request_id'], unique=False)
        op.create_index(op.f('ix_device_loans_status'), 'device_loans', ['status'], unique=False)


def downgrade() -> None:
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f('ix_device_loans_status'), table_name='device_loans')
    op.drop_index(op.f('ix_device_loans_request_id'), table_name='device_loans')
    op.drop_index(op.f('ix_device_loans_device_id'), table_name='device_loans')
    op.drop_index(op.f('ix_device_loans_borrower_id'), table_name='device_loans')
    op.drop_table('device_loans')
    op.drop_index(op.f('ix_device_assignments_status'), table_name='device_assignments')
    op.drop_index(op.f('ix_device_assignments_employee_id'), table_name='device_assignments')
    op.drop_index(op.f('ix_device_assignments_device_id'), table_name='device_assignments')
    op.drop_table('device_assignments')
    op.drop_index(op.f('ix_loan_requests_status'), table_name='loan_requests')
    op.drop_index(op.f('ix_loan_requests_applicant_id'), table_name='loan_requests')
    op.drop_index(op.f('ix_loan_requests_activity_id'), table_name='loan_requests')
    op.drop_table('loan_requests')
    op.drop_index(op.f('ix_idle_reports_status'), table_name='idle_reports')
    op.drop_index(op.f('ix_idle_reports_employee_id'), table_name='idle_reports')
    op.drop_index(op.f('ix_idle_reports_device_id'), table_name='idle_reports')
    op.drop_table('idle_reports')
    op.drop_index(op.f('ix_device_usage_reports_employee_id'), table_name='device_usage_reports')
    op.drop_index(op.f('ix_device_usage_reports_device_id'), table_name='device_usage_reports')
    op.drop_index(op.f('ix_device_usage_reports_created_at'), table_name='device_usage_reports')
    op.drop_table('device_usage_reports')
    op.drop_index(op.f('ix_device_transactions_device_id'), table_name='device_transactions')
    op.drop_index(op.f('ix_device_transactions_created_at'), table_name='device_transactions')
    op.drop_table('device_transactions')
    op.drop_index(op.f('ix_device_applications_status'), table_name='device_applications')
    op.drop_index(op.f('ix_device_applications_applicant_id'), table_name='device_applications')
    op.drop_table('device_applications')
    op.drop_table('system_settings')
    op.drop_index(op.f('ix_devices_status'), table_name='devices')
    op.drop_index(op.f('ix_devices_owner_id'), table_name='devices')
    op.drop_index(op.f('ix_devices_holder_id'), table_name='devices')
    op.drop_index(op.f('ix_devices_code'), table_name='devices')
    op.drop_table('devices')
    op.drop_table('activities')
    op.drop_table('employees')
    # ### end Alembic commands ###
