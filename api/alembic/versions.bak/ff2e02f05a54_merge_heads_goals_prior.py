"""merge heads: goals + prior

Revision ID: ff2e02f05a54
Revises: 14950771839d, 7c1875258bb8
Create Date: 2025-10-18 13:36:56.548145

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ff2e02f05a54'
down_revision: Union[str, None] = ('14950771839d', '7c1875258bb8')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
