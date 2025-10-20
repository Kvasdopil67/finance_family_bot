"""goals: add contributions + fields

Revision ID: 7c1875258bb8
Revises: 
Create Date: 2025-10-18 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '7c1875258bb8'
down_revision = None
branch_labels = None
depends_on = None

# Enum for goal status
goal_status_enum = sa.Enum('active', 'completed', 'cancelled', name='goal_status')

def upgrade():
    bind = op.get_bind()
    # 1) create enum type (if not exists)
    goal_status_enum.create(bind, checkfirst=True)

    # 2) extend table goals
    op.add_column('goals', sa.Column('is_family', sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.add_column('goals', sa.Column('created_by_user_id', sa.BigInteger(), nullable=True))
    op.add_column('goals', sa.Column('status', goal_status_enum, server_default='active', nullable=False))

    # FK to users(id)
    op.create_foreign_key(
        'fk_goals_created_by_user_id_users',
        'goals', 'users',
        ['created_by_user_id'], ['id'],
        ondelete='SET NULL'
    )

    # 3) backfill data for existing rows
    # - created_by_user_id <- users.owner (previously goals.user_id)
    op.execute("""
        UPDATE goals
        SET created_by_user_id = user_id
    """)
    # - is_family = TRUE where family_id is not null OR include_family = TRUE
    op.execute("""
        UPDATE goals
        SET is_family = TRUE
        WHERE family_id IS NOT NULL OR include_family = TRUE
    """)

    # 4) create contributions table
    op.create_table(
        'goal_contributions',
        sa.Column('id', sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column('goal_id', sa.BigInteger(), sa.ForeignKey('goals.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.BigInteger(), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('occurred_at', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('amount > 0', name='ck_goal_contributions_amount_positive')
    )

    # helpful indexes
    op.create_index('ix_goal_contributions_goal_occurred_at', 'goal_contributions', ['goal_id', 'occurred_at'], unique=False)
    op.create_index('ix_goal_contributions_user_occurred_at', 'goal_contributions', ['user_id', 'occurred_at'], unique=False)

    # 5) remove server defaults (optional)
    op.alter_column('goals', 'is_family', server_default=None)
    op.alter_column('goals', 'status', server_default=None)


def downgrade():
    # drop indexes and table
    op.drop_index('ix_goal_contributions_user_occurred_at', table_name='goal_contributions')
    op.drop_index('ix_goal_contributions_goal_occurred_at', table_name='goal_contributions')
    op.drop_table('goal_contributions')

    # drop FKs/columns on goals
    op.drop_constraint('fk_goals_created_by_user_id_users', 'goals', type_='foreignkey')
    op.drop_column('goals', 'status')
    op.drop_column('goals', 'created_by_user_id')
    op.drop_column('goals', 'is_family')

    # drop enum type
    bind = op.get_bind()
    goal_status_enum.drop(bind, checkfirst=True)
