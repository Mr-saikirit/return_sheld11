"""fix showcase risk signal response fields

Revision ID: 7bd4c8a9e3f1
Revises: f3c7b2a1d9e4
Create Date: 2026-12-05
"""
from alembic import op
import sqlalchemy as sa


revision = "7bd4c8a9e3f1"
down_revision = "f3c7b2a1d9e4"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    returns = sa.table(
        "return_requests",
        sa.column("id", sa.Integer()),
        sa.column("return_reference", sa.String()),
    )
    assessments = sa.table(
        "risk_assessments",
        sa.column("return_request_id", sa.Integer()),
        sa.column("risk_level", sa.String()),
        sa.column("signals", sa.JSON()),
    )

    rows = bind.execute(
        sa.select(
            assessments.c.return_request_id,
            assessments.c.risk_level,
            assessments.c.signals,
        )
        .select_from(
            assessments.join(
                returns,
                assessments.c.return_request_id == returns.c.id,
            )
        )
        .where(returns.c.return_reference.like("DEMO-RET-%"))
    ).all()

    for row in rows:
        signals = row.signals or []
        normalized_signals = []
        for signal in signals:
            if not isinstance(signal, dict) or signal.get("name") != "showcase_seed":
                normalized_signals.append(signal)
                continue

            contribution = signal.get("score_contribution", signal.get("contribution"))
            reason = signal.get("reason")
            if contribution is None or reason is None:
                raise RuntimeError("Showcase risk signal is missing required response data")

            normalized_signals.append(
                {
                    "name": "showcase_seed",
                    "score_contribution": contribution,
                    "severity": signal.get("severity", row.risk_level),
                    "reason": reason,
                    "raw_value": signal.get("raw_value", signal.get("value")),
                }
            )

        if normalized_signals != signals:
            bind.execute(
                assessments.update()
                .where(assessments.c.return_request_id == row.return_request_id)
                .values(signals=normalized_signals)
            )


def downgrade():
    pass
