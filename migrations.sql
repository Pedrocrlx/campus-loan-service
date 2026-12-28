BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE device_units (
    id UUID NOT NULL, 
    device_model_id UUID NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX ix_device_units_device_model_id ON device_units (device_model_id);

CREATE TABLE students (
    id TEXT NOT NULL, 
    email TEXT NOT NULL, 
    PRIMARY KEY (id)
);

CREATE TYPE loan_status AS ENUM ('reserved', 'collected', 'returned');

CREATE TABLE loans (
    id UUID NOT NULL, 
    student_id TEXT NOT NULL, 
    device_unit_id UUID NOT NULL, 
    status loan_status NOT NULL, 
    reserved_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    collected_at TIMESTAMP WITH TIME ZONE, 
    due_at TIMESTAMP WITH TIME ZONE, 
    returned_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_loans_status_timestamps CHECK ((status = 'reserved' AND collected_at IS NULL AND due_at IS NULL AND returned_at IS NULL) OR (status = 'collected' AND collected_at IS NOT NULL AND due_at IS NOT NULL AND returned_at IS NULL) OR (status = 'returned' AND collected_at IS NOT NULL AND due_at IS NOT NULL AND returned_at IS NOT NULL)), 
    CONSTRAINT ck_loans_duration CHECK (collected_at IS NULL OR due_at = collected_at + interval '48 hours'), 
    CONSTRAINT ck_loans_collection_chronology CHECK (collected_at IS NULL OR collected_at >= reserved_at), 
    CONSTRAINT ck_loans_return_chronology CHECK (returned_at IS NULL OR returned_at >= collected_at), 
    FOREIGN KEY(device_unit_id) REFERENCES device_units (id), 
    FOREIGN KEY(student_id) REFERENCES students (id)
);

CREATE UNIQUE INDEX uq_loans_active_unit ON loans (device_unit_id) WHERE status IN ('reserved', 'collected');

CREATE TYPE waitlist_status AS ENUM ('pending', 'notified');

CREATE TABLE waitlist_subscriptions (
    id UUID NOT NULL, 
    student_id TEXT NOT NULL, 
    device_model_id UUID NOT NULL, 
    status waitlist_status NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    notified_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_waitlist_subscriptions_notification CHECK ((status = 'pending' AND notified_at IS NULL) OR (status = 'notified' AND notified_at IS NOT NULL AND notified_at >= created_at)), 
    FOREIGN KEY(student_id) REFERENCES students (id)
);

INSERT INTO device_units (id, device_model_id) VALUES
    ('d3a636eb-36d3-5331-a6f7-174893af60db', '00000000-0000-0000-0000-000000000001'),
    ('1bc7f1d1-f5a7-57ee-9403-9e078a171af2', '00000000-0000-0000-0000-000000000001'),
    ('9bb52c94-1c8f-5d34-b20d-756ffb81a57f', '00000000-0000-0000-0000-000000000001'),
    ('97265f3d-933e-5fd5-ab57-a782f478ac67', '00000000-0000-0000-0000-000000000002'),
    ('3315a2b4-7935-56a0-98b7-8a65a05f8f19', '00000000-0000-0000-0000-000000000002'),
    ('87c6ec10-f13f-5a3c-a299-d8d5e7a1790a', '00000000-0000-0000-0000-000000000003'),
    ('77ec8c97-984a-5020-95e2-6b7823a0ba1e', '00000000-0000-0000-0000-000000000004'),
    ('0e98e305-e6b2-52da-9865-0e819ba96c0c', '00000000-0000-0000-0000-000000000005'),
    ('46cdb6aa-117c-5fb0-a3df-75bbaa58dc67', '00000000-0000-0000-0000-000000000005'),
    ('6a87adea-c81e-533d-8550-1ae75a5ae6dc', '00000000-0000-0000-0000-000000000006'),
    ('01cae43e-f671-5445-b718-8418cdb12122', '00000000-0000-0000-0000-000000000007'),
    ('5f7ee7c0-3837-547f-8ab1-993dc08c7f16', '00000000-0000-0000-0000-000000000007'),
    ('2c865bd6-9b1f-56cd-af9f-71b87e2d1227', '00000000-0000-0000-0000-000000000008')
ON CONFLICT (id) DO NOTHING;;

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

ALTER TABLE loans DROP CONSTRAINT ck_loans_status_timestamps;

ALTER TABLE loans DROP CONSTRAINT ck_loans_duration;

UPDATE loans SET due_at = reserved_at + interval '48 hours' WHERE due_at IS DISTINCT FROM reserved_at + interval '48 hours';

ALTER TABLE loans ALTER COLUMN due_at SET NOT NULL;

ALTER TABLE loans ADD CONSTRAINT ck_loans_status_timestamps CHECK ((status = 'reserved' AND collected_at IS NULL AND returned_at IS NULL) OR (status = 'collected' AND collected_at IS NOT NULL AND returned_at IS NULL) OR (status = 'returned' AND collected_at IS NOT NULL AND returned_at IS NOT NULL));

ALTER TABLE loans ADD CONSTRAINT ck_loans_duration CHECK (due_at = reserved_at + interval '48 hours');

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0002 -> 0003

ALTER TABLE loans ADD COLUMN device_model_id UUID;

UPDATE loans SET device_model_id = device_units.device_model_id FROM device_units WHERE loans.device_unit_id = device_units.id;

ALTER TABLE loans ALTER COLUMN device_model_id SET NOT NULL;

ALTER TABLE device_units ADD CONSTRAINT uq_device_units_id_model UNIQUE (id, device_model_id);

ALTER TABLE loans DROP CONSTRAINT loans_device_unit_id_fkey;

ALTER TABLE loans ADD CONSTRAINT fk_loans_unit_model FOREIGN KEY(device_unit_id, device_model_id) REFERENCES device_units (id, device_model_id);

CREATE UNIQUE INDEX uq_active_loan_student_model ON loans (student_id, device_model_id) WHERE status IN ('reserved', 'collected');

UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0002';

-- Running upgrade 0003 -> 0004

CREATE UNIQUE INDEX uq_waitlist_pending_student_model ON waitlist_subscriptions (student_id, device_model_id) WHERE status = 'pending';

UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';

COMMIT;

