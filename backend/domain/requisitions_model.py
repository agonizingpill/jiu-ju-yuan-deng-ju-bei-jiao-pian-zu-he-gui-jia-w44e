from sqlalchemy import Column, Float, ForeignKey, JSON, String, Table

from core.db import metadata


requisitions = Table('gel_requisitions', metadata,
    Column('code', String(64), primary_key=True),
    Column('box', String(160), ForeignKey('filter_boxes.code'), nullable=False),
    Column('lamps', JSON, nullable=False),
    Column('allocation', JSON, nullable=False),
    Column('total_deviation', Float, nullable=False),
    Column('status', String(32), nullable=False),
)
