CREATE SEQUENCE IF NOT EXISTS case_seq;
CREATE SEQUENCE IF NOT EXISTS ticket_seq;
CREATE SEQUENCE IF NOT EXISTS artifact_seq;

CREATE TABLE IF NOT EXISTS tokens (
  token_hash  text PRIMARY KEY,
  principal   text NOT NULL,
  label       text NOT NULL DEFAULT '',
  scopes      text[] NOT NULL,
  projects    text[] NOT NULL DEFAULT '{*}',
  created_at  timestamptz NOT NULL DEFAULT now(),
  revoked_at  timestamptz
);

CREATE TABLE IF NOT EXISTS workflows (
  name        text NOT NULL,
  version     int  NOT NULL,
  state       text NOT NULL CHECK (state IN ('draft','active','retired')),
  source      text NOT NULL,
  created_by  text NOT NULL,
  activated_by text,
  created_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (name, version)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_workflow ON workflows(name) WHERE state = 'active';

CREATE TABLE IF NOT EXISTS cases (
  id          text PRIMARY KEY DEFAULT 'C-' || nextval('case_seq'),
  project     text NOT NULL,
  title       text NOT NULL,
  goal        text NOT NULL DEFAULT '',
  state       text NOT NULL DEFAULT 'open' CHECK (state IN ('open','done','cancelled')),
  workflow    text,
  inputs      jsonb NOT NULL DEFAULT '{}',
  external_ref text UNIQUE,
  created_by  text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  closed_at   timestamptz
);

CREATE TABLE IF NOT EXISTS resources (
  name        text PRIMARY KEY,
  capacity    int NOT NULL CHECK (capacity >= 0)
);

CREATE TABLE IF NOT EXISTS tickets (
  id          text PRIMARY KEY DEFAULT 'T-' || nextval('ticket_seq'),
  seq         bigserial,
  case_id     text NOT NULL REFERENCES cases(id),
  key         text NOT NULL,
  title       text NOT NULL,
  instructions text NOT NULL DEFAULT '',
  state       text NOT NULL CHECK (state IN
    ('blocked','approval','ready','running','waiting','review','done','skipped','failed','superseded','cancelled')),
  requires    text[] NOT NULL DEFAULT '{}',
  resources   text[] NOT NULL DEFAULT '{}',
  priority    int NOT NULL DEFAULT 2 CHECK (priority BETWEEN 0 AND 4),
  gate_before boolean NOT NULL DEFAULT false,
  gate_after  boolean NOT NULL DEFAULT false,
  assignee    text,
  feedback    text,
  supersedes  text REFERENCES tickets(id),
  attempts    int NOT NULL DEFAULT 0,
  max_attempts int NOT NULL DEFAULT 3,
  not_before  timestamptz NOT NULL DEFAULT now(),
  lease_id    uuid,
  lease_owner text,
  lease_platform text,
  lease_ttl   int,
  lease_expires_at timestamptz,
  last_lease_id uuid,
  handoff     jsonb,
  worked_by   text,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  CHECK ((state = 'running') = (lease_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS tickets_ready ON tickets(priority, seq) WHERE state = 'ready';
CREATE INDEX IF NOT EXISTS tickets_running ON tickets(lease_expires_at) WHERE state = 'running';
CREATE INDEX IF NOT EXISTS tickets_case ON tickets(case_id, seq);

CREATE TABLE IF NOT EXISTS ticket_deps (
  ticket_id   text NOT NULL REFERENCES tickets(id),
  needs_id    text NOT NULL REFERENCES tickets(id),
  PRIMARY KEY (ticket_id, needs_id),
  CHECK (ticket_id <> needs_id)
);
CREATE INDEX IF NOT EXISTS deps_needs ON ticket_deps(needs_id);

CREATE TABLE IF NOT EXISTS questions (
  id          bigserial PRIMARY KEY,
  case_id     text NOT NULL REFERENCES cases(id),
  ticket_id   text NOT NULL REFERENCES tickets(id),
  question    text NOT NULL,
  asked_by    text NOT NULL,
  asked_at    timestamptz NOT NULL DEFAULT now(),
  answer      text,
  answered_by text,
  answered_at timestamptz
);

CREATE TABLE IF NOT EXISTS artifacts (
  id          text PRIMARY KEY DEFAULT 'A-' || nextval('artifact_seq'),
  case_id     text NOT NULL REFERENCES cases(id),
  ticket_id   text NOT NULL REFERENCES tickets(id),
  name        text NOT NULL,
  uri         text,
  content     bytea,
  size        bigint,
  sha256      text,
  created_by  text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  CHECK ((uri IS NULL) <> (content IS NULL))
);
CREATE INDEX IF NOT EXISTS artifacts_case ON artifacts(case_id);

CREATE TABLE IF NOT EXISTS schedules (
  name        text PRIMARY KEY,
  cron        text NOT NULL,
  timezone    text NOT NULL DEFAULT 'UTC',
  workflow    text NOT NULL,
  project     text NOT NULL,
  title       text NOT NULL,
  inputs      jsonb NOT NULL DEFAULT '{}',
  enabled     boolean NOT NULL DEFAULT true,
  next_run_at timestamptz NOT NULL,
  last_error  text,
  created_by  text NOT NULL
);

-- The audit trail. A trigger refuses UPDATE and DELETE.
CREATE TABLE IF NOT EXISTS events (
  id          bigserial PRIMARY KEY,
  at          timestamptz NOT NULL DEFAULT now(),
  case_id     text REFERENCES cases(id),
  ticket_id   text REFERENCES tickets(id),
  type        text NOT NULL,
  actor       text NOT NULL,
  platform    text,
  data        jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS events_case ON events(case_id, id);

CREATE OR REPLACE FUNCTION events_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN RAISE EXCEPTION 'events are append-only'; END $$;
CREATE OR REPLACE TRIGGER events_no_change BEFORE UPDATE OR DELETE ON events
  FOR EACH ROW EXECUTE FUNCTION events_append_only();

-- Messages for people, written in the same transaction as the change that caused them.
CREATE TABLE IF NOT EXISTS outbox (
  id          bigserial PRIMARY KEY,
  payload     jsonb NOT NULL,
  attempts    int NOT NULL DEFAULT 0,
  next_try_at timestamptz NOT NULL DEFAULT now()
);

-- --- people, skills and the workflow builder ---

ALTER TABLE tokens ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'token';  -- token, agent or session
ALTER TABLE tokens ADD COLUMN IF NOT EXISTS expires_at timestamptz;
ALTER TABLE tokens ADD COLUMN IF NOT EXISTS id bigserial;
CREATE INDEX IF NOT EXISTS tokens_principal ON tokens(principal);

ALTER TABLE tickets ADD COLUMN IF NOT EXISTS skill text;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS by text;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS deliver text NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS login_failures (
  username    text NOT NULL,
  at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS login_failures_user ON login_failures(username, at);

-- A machine that asked to be connected, until its owner says yes in the browser.
CREATE TABLE IF NOT EXISTS device_logins (
  device_hash text PRIMARY KEY,
  user_code   text NOT NULL UNIQUE,
  label       text NOT NULL,
  principal   text,
  projects    text[],
  expires_at  timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS skills (
  source      text NOT NULL CHECK (source IN ('folder','published')),
  name        text NOT NULL,
  description text NOT NULL,
  owner       text NOT NULL DEFAULT '',
  body        text NOT NULL,
  path        text,                      -- inside the catalog folder
  added_by    text NOT NULL,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, name)
);
CREATE TABLE IF NOT EXISTS catalog_status (
  one         boolean PRIMARY KEY DEFAULT true CHECK (one),
  synced_at   timestamptz NOT NULL,
  problems    jsonb NOT NULL
);

-- A workflow that someone is still working out. Only its owner sees it, because it holds a conversation.
CREATE SEQUENCE IF NOT EXISTS design_seq;
CREATE TABLE IF NOT EXISTS designs (
  id          text PRIMARY KEY DEFAULT 'D-' || nextval('design_seq'),
  owner       text NOT NULL,
  lang        text NOT NULL,
  mode        text NOT NULL CHECK (mode IN ('llm','guided')),
  base        text,                      -- the workflow this will be a new version of
  draft       jsonb NOT NULL,
  settled     text[] NOT NULL DEFAULT '{}',
  messages    jsonb NOT NULL DEFAULT '[]',
  rev         int NOT NULL DEFAULT 1,
  turn        int NOT NULL DEFAULT 0,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS designs_owner ON designs(owner, updated_at DESC);

ALTER TABLE designs ADD COLUMN IF NOT EXISTS doing text;  -- what the interviewer looks at right now
ALTER TABLE designs ADD COLUMN IF NOT EXISTS proposed jsonb NOT NULL DEFAULT '{}';  -- topic: what the person has yet to confirm

-- --- keeping the relay moving ---

ALTER TABLE tickets ADD COLUMN IF NOT EXISTS outputs text[] NOT NULL DEFAULT '{}';  -- must be attached before 'done'
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS reviewer text;           -- who decides at the gates
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS skill_version text;      -- the copy the worker said it used
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS reminded_since timestamptz;  -- the wait that `reminders` counts for
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS reminders int NOT NULL DEFAULT 0;
ALTER TABLE questions ADD COLUMN IF NOT EXISTS options text[] NOT NULL DEFAULT '{}';

-- What someone who ran a workflow would change about it, for whoever edits it next.
CREATE TABLE IF NOT EXISTS suggestions (
  id          bigserial PRIMARY KEY,
  workflow    text NOT NULL,
  version     int  NOT NULL,
  ticket_id   text NOT NULL REFERENCES tickets(id),
  text        text NOT NULL,
  created_by  text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  closed_by   text,
  closed_at   timestamptz
);
CREATE INDEX IF NOT EXISTS suggestions_open ON suggestions(workflow) WHERE closed_at IS NULL;

-- Someone tries a workflow before others see it. Only this person sees the case.
ALTER TABLE cases ADD COLUMN IF NOT EXISTS trial_of text;
-- A version of a workflow that its author wants to open to everyone. Someone else decides.
CREATE TABLE IF NOT EXISTS workflow_reviews (
  id          bigserial PRIMARY KEY,
  workflow    text NOT NULL,
  version     int  NOT NULL,
  base        int,                       -- the active version when it was asked. NULL: there was none
  reviewer    text,                      -- an account. NULL: anyone who may approve
  note        text NOT NULL DEFAULT '',
  asked_by    text NOT NULL,
  asked_at    timestamptz NOT NULL DEFAULT now(),
  approved    boolean,                   -- NULL with closed_at: taken back
  comment     text NOT NULL DEFAULT '',
  decided_by  text,
  closed_at   timestamptz,
  FOREIGN KEY (workflow, version) REFERENCES workflows(name, version)
);
CREATE UNIQUE INDEX IF NOT EXISTS workflow_reviews_open ON workflow_reviews(workflow, version) WHERE closed_at IS NULL;

-- What agents on workstations asked the server's own agent, and what it advised. Only the asker sees it here.
CREATE SEQUENCE IF NOT EXISTS consult_seq;
CREATE TABLE IF NOT EXISTS consults (
  id          text PRIMARY KEY DEFAULT 'Q-' || nextval('consult_seq'),
  owner       text NOT NULL,
  kind        text NOT NULL CHECK (kind IN ('question','handoff')),
  ticket_id   text REFERENCES tickets(id),
  lease_id    uuid,                      -- for a handoff: it is checked once for each time a ticket is held
  question    text NOT NULL DEFAULT '',
  state       text NOT NULL DEFAULT 'thinking' CHECK (state IN ('thinking','done','failed')),
  result      jsonb NOT NULL DEFAULT '{}',
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS consults_owner ON consults(owner, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS one_check_per_lease ON consults(ticket_id, lease_id) WHERE kind = 'handoff';

-- Work for the model that waits or is being done. A job is deleted in the transaction that saves its result.
CREATE TABLE IF NOT EXISTS jobs (
  id          bigserial PRIMARY KEY,
  kind        text NOT NULL,             -- interview or consult
  ref         text NOT NULL,             -- the row it is about
  owner       text NOT NULL,
  claim       uuid,                      -- of the server that works on it. Whoever takes it next gets another
  alive_until timestamptz,               -- that server says again and again that it is still there
  tries       int NOT NULL DEFAULT 0,
  start_before timestamptz,              -- nobody needs it after that
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (kind, ref),
  CHECK ((claim IS NULL) = (alive_until IS NULL))
);
ALTER TABLE consults ADD COLUMN IF NOT EXISTS handoff jsonb;  -- what is being checked
ALTER TABLE consults ADD COLUMN IF NOT EXISTS projects text[] NOT NULL DEFAULT '{}';  -- what the asker may see
ALTER TABLE consults ADD COLUMN IF NOT EXISTS platform text;
ALTER TABLE consults DROP COLUMN IF EXISTS busy_until;
ALTER TABLE designs DROP COLUMN IF EXISTS busy_until;

-- Steps that people do on the web page together with Batonlane's agent. The ticket itself is held with a lease, like
-- everywhere else. This is the conversation, which outlives a lease.
CREATE SEQUENCE IF NOT EXISTS run_seq;
CREATE TABLE IF NOT EXISTS runs (
  id          text PRIMARY KEY DEFAULT 'R-' || nextval('run_seq'),
  ticket_id   text NOT NULL REFERENCES tickets(id),
  owner       text NOT NULL,
  projects    text[] NOT NULL,           -- what the owner could see when they last acted
  lease_id    uuid,                      -- the owner's current one. Another one on the ticket: it went on elsewhere
  state       text NOT NULL CHECK (state IN ('thinking','asking','confirming','review','problem','left','done')),
  lang        text NOT NULL DEFAULT 'en',
  skill       jsonb,                     -- the text and version it began with
  history     jsonb NOT NULL DEFAULT '[]',  -- for the model
  messages    jsonb NOT NULL DEFAULT '[]',  -- for the person
  live        text NOT NULL DEFAULT '',  -- what the model is writing right now
  queued      text[] NOT NULL DEFAULT '{}',  -- what the person said meanwhile
  handoff     jsonb,                     -- the draft
  usage       jsonb NOT NULL DEFAULT '{"calls": 0, "input": 0, "output": 0}',
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (ticket_id, owner)
);
-- Every tool the agent used. For a call that changes something elsewhere, 'started' is written before it goes out, so
-- a server that dies in between leaves a trace, and nobody repeats the call without asking.
CREATE TABLE IF NOT EXISTS run_calls (
  n           bigserial PRIMARY KEY,
  run_id      text NOT NULL REFERENCES runs(id),
  key         text NOT NULL,             -- which call of which answer of the model
  connection  text,                      -- NULL: a tool of Batonlane itself
  tool        text NOT NULL,
  kind        text NOT NULL CHECK (kind IN ('read','confirm')),
  args        jsonb NOT NULL,
  state       text NOT NULL CHECK (state IN ('asked','approved','denied','started','unknown','done','failed')),
  result      text,
  decided_by  text,
  started_at  timestamptz,
  ended_at    timestamptz,
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, key)
);
CREATE INDEX IF NOT EXISTS run_calls_busy ON run_calls (connection) WHERE state='started';
-- Long work that a call started in another system. The server asks how it goes, without the model.
CREATE TABLE IF NOT EXISTS run_jobs (
  n           bigint PRIMARY KEY REFERENCES run_calls(n),   -- the call that started it
  run_id      text NOT NULL REFERENCES runs(id),
  connection  text NOT NULL,
  tool        text NOT NULL,
  job         text NOT NULL,             -- its id over there
  state       text NOT NULL DEFAULT 'open' CHECK (state IN ('open','finished','late','unreachable','dropped')),
  status      text NOT NULL DEFAULT '',  -- the last answer
  misses      int NOT NULL DEFAULT 0,    -- questions in a row without an answer
  next_at     timestamptz NOT NULL,
  until       timestamptz NOT NULL,
  asked_at    timestamptz
);
CREATE INDEX IF NOT EXISTS run_jobs_open ON run_jobs (next_at) WHERE state='open';

-- --- decisions by several people, ways back, and branches ---

ALTER TABLE tickets ADD COLUMN IF NOT EXISTS candidates text[] NOT NULL DEFAULT '{}';  -- without an assignee: only these may take it
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS approvers text[] NOT NULL DEFAULT '{}';   -- in this order, before it starts
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS reviewers text[] NOT NULL DEFAULT '{}';   -- in this order, of the result
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS judged text[] NOT NULL DEFAULT '{}';      -- who already said yes at this gate
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS results text[] NOT NULL DEFAULT '{}';     -- how it can end, when that decides what comes next
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS result text;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS only_if_step text;                        -- the key of a step it needs
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS only_if_results text[] NOT NULL DEFAULT '{}';
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS routes jsonb NOT NULL DEFAULT '[]';       -- the ways back that the workflow foresees
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS unused boolean NOT NULL DEFAULT false;    -- skipped, because the work went another way

-- --- what people fill in and upload ---

-- A file that was uploaded and does not belong to anything yet: a case or a step takes it, or it is deleted after a day.
CREATE SEQUENCE IF NOT EXISTS upload_seq;
CREATE TABLE IF NOT EXISTS uploads (
  id          text PRIMARY KEY DEFAULT 'U-' || nextval('upload_seq'),
  owner       text NOT NULL,
  name        text NOT NULL,
  content     bytea NOT NULL,
  size        bigint NOT NULL,
  sha256      text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS uploads_owner ON uploads(owner);

ALTER TABLE artifacts ALTER COLUMN ticket_id DROP NOT NULL;                             -- NULL: given when the case began
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS input text;                             -- the field it was uploaded in
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS replaced boolean NOT NULL DEFAULT false;  -- by another file in that field
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS asks jsonb NOT NULL DEFAULT '[]';          -- what whoever does it fills in
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS answers jsonb NOT NULL DEFAULT '{}';       -- name: what was filled in
ALTER TABLE runs ADD COLUMN IF NOT EXISTS filling boolean NOT NULL DEFAULT false;       -- the agent waits for that

-- --- workflows that were put away ---

-- What is known about a workflow besides its versions. Most have no row here.
CREATE TABLE IF NOT EXISTS workflow_shelf (
  name        text PRIMARY KEY,
  last_version int NOT NULL DEFAULT 0,   -- of the versions that were deleted. No number is given twice, because runs name it
  owner       text,                      -- when the version that said so was deleted
  archived_version int,                  -- the one that was open, and is again after a restore. NULL: not archived
  archived_by text,
  archived_at timestamptz,
  CHECK ((archived_version IS NULL) = (archived_at IS NULL))
);
