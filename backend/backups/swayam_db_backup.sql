--
-- PostgreSQL database dump
--

\restrict M29STk84n383pKHZkoXeTcKF9WthHGoc7CeB7e2WF0cSM62hV5bq7J9L3pCfcAc

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: assignment_status_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.assignment_status_enum AS ENUM (
    'ASSIGNED',
    'ACCEPTED',
    'REJECTED',
    'IN_PROGRESS',
    'COMPLETED',
    'CANCELLED'
);


ALTER TYPE public.assignment_status_enum OWNER TO swayam_user;

--
-- Name: device_platform_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.device_platform_enum AS ENUM (
    'ANDROID',
    'IOS'
);


ALTER TYPE public.device_platform_enum OWNER TO swayam_user;

--
-- Name: incident_severity_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.incident_severity_enum AS ENUM (
    'LOW',
    'MEDIUM',
    'HIGH',
    'CRITICAL'
);


ALTER TYPE public.incident_severity_enum OWNER TO swayam_user;

--
-- Name: incident_status_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.incident_status_enum AS ENUM (
    'PENDING',
    'ASSIGNED',
    'IN_PROGRESS',
    'RESOLVED',
    'CANCELLED'
);


ALTER TYPE public.incident_status_enum OWNER TO swayam_user;

--
-- Name: incident_type_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.incident_type_enum AS ENUM (
    'FIRE',
    'ROAD_ACCIDENT',
    'FLOOD',
    'MEDICAL_EMERGENCY',
    'CRIME',
    'BUILDING_COLLAPSE',
    'OTHER'
);


ALTER TYPE public.incident_type_enum OWNER TO swayam_user;

--
-- Name: media_type_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.media_type_enum AS ENUM (
    'IMAGE',
    'VIDEO',
    'AUDIO'
);


ALTER TYPE public.media_type_enum OWNER TO swayam_user;

--
-- Name: notification_type_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.notification_type_enum AS ENUM (
    'INCIDENT_CREATED',
    'INCIDENT_ASSIGNED',
    'INCIDENT_STATUS_UPDATED',
    'SOS_ALERT'
);


ALTER TYPE public.notification_type_enum OWNER TO swayam_user;

--
-- Name: sms_delivery_status_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.sms_delivery_status_enum AS ENUM (
    'QUEUED',
    'ATTEMPTED',
    'SENT',
    'FAILED',
    'CONFIRMED'
);


ALTER TYPE public.sms_delivery_status_enum OWNER TO swayam_user;

--
-- Name: user_role_enum; Type: TYPE; Schema: public; Owner: swayam_user
--

CREATE TYPE public.user_role_enum AS ENUM (
    'CITIZEN',
    'VOLUNTEER',
    'ADMIN'
);


ALTER TYPE public.user_role_enum OWNER TO swayam_user;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: admin_audit_logs; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.admin_audit_logs (
    id uuid NOT NULL,
    admin_id uuid,
    action character varying(64) NOT NULL,
    target_type character varying(64) NOT NULL,
    target_id uuid NOT NULL,
    details text,
    reason text,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.admin_audit_logs OWNER TO swayam_user;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO swayam_user;

--
-- Name: device_tokens; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.device_tokens (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    token character varying(512) NOT NULL,
    platform public.device_platform_enum NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.device_tokens OWNER TO swayam_user;

--
-- Name: emergency_contacts; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.emergency_contacts (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    name character varying(255) NOT NULL,
    phone_number character varying(32) NOT NULL,
    relationship character varying(100),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.emergency_contacts OWNER TO swayam_user;

--
-- Name: incident_assignments; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.incident_assignments (
    id uuid NOT NULL,
    incident_id uuid NOT NULL,
    volunteer_id uuid NOT NULL,
    status public.assignment_status_enum NOT NULL,
    notes text,
    assigned_at timestamp with time zone DEFAULT now() NOT NULL,
    responded_at timestamp with time zone,
    completed_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.incident_assignments OWNER TO swayam_user;

--
-- Name: incident_media; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.incident_media (
    id uuid NOT NULL,
    incident_id uuid NOT NULL,
    uploader_id uuid,
    media_type public.media_type_enum NOT NULL,
    file_url character varying(1024) NOT NULL,
    file_name character varying(255),
    file_size integer,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    content_type character varying(100),
    ai_predicted_category character varying(50),
    ai_confidence double precision,
    ai_status character varying(50),
    ai_processed_at timestamp with time zone,
    ai_error text
);


ALTER TABLE public.incident_media OWNER TO swayam_user;

--
-- Name: incidents; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.incidents (
    id uuid NOT NULL,
    title character varying(255),
    description text,
    incident_type public.incident_type_enum,
    severity public.incident_severity_enum NOT NULL,
    status public.incident_status_enum NOT NULL,
    latitude numeric(10,7) NOT NULL,
    longitude numeric(10,7) NOT NULL,
    address text,
    reporter_id uuid,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    operational_priority public.incident_severity_enum DEFAULT 'MEDIUM'::public.incident_severity_enum NOT NULL,
    ai_suggested_severity public.incident_severity_enum,
    ai_severity_confidence double precision,
    ai_severity_reasoning text,
    ai_severity_factors jsonb,
    ai_severity_status character varying(50),
    ai_severity_processed_at timestamp with time zone,
    estimated_volunteers_needed integer,
    dispatched_volunteers_count integer,
    volunteer_matching_status character varying(50),
    volunteer_matching_metadata jsonb
);


ALTER TABLE public.incidents OWNER TO swayam_user;

--
-- Name: notifications; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.notifications (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    incident_id uuid,
    notification_type public.notification_type_enum NOT NULL,
    title character varying(255) NOT NULL,
    message text NOT NULL,
    is_read boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.notifications OWNER TO swayam_user;

--
-- Name: sms_logs; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.sms_logs (
    id uuid NOT NULL,
    incident_id uuid,
    user_id uuid,
    contact_id uuid,
    recipient_phone_masked character varying(32) NOT NULL,
    provider character varying(50) NOT NULL,
    status public.sms_delivery_status_enum NOT NULL,
    provider_message_id character varying(255),
    error_type character varying(50),
    error_message character varying(500),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.sms_logs OWNER TO swayam_user;

--
-- Name: user_credentials; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.user_credentials (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    hashed_password character varying(255) NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.user_credentials OWNER TO swayam_user;

--
-- Name: users; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.users (
    id uuid NOT NULL,
    full_name character varying(255) NOT NULL,
    phone_number character varying(32) NOT NULL,
    email character varying(255),
    role public.user_role_enum NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.users OWNER TO swayam_user;

--
-- Name: volunteers; Type: TABLE; Schema: public; Owner: swayam_user
--

CREATE TABLE public.volunteers (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    is_available boolean NOT NULL,
    current_latitude numeric(10,7),
    current_longitude numeric(10,7),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.volunteers OWNER TO swayam_user;

--
-- Data for Name: admin_audit_logs; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.admin_audit_logs (id, admin_id, action, target_type, target_id, details, reason, created_at) FROM stdin;
d75585ec-634f-4ca8-bfd2-9bb2b01c47ff	3ac3e365-5247-46b6-ab3b-ec4894222ee1	VOLUNTEER_AVAILABILITY_OVERRIDE	VOLUNTEER	0064a649-44a9-4d41-ab90-308a50e0453d	{"old_is_available": true, "new_is_available": false}	Availability overridden by command center administrator	2026-10-29 23:28:47.198718+05:30
cb5e4a7f-f0d8-4ab6-8010-d9eba78feed9	3ac3e365-5247-46b6-ab3b-ec4894222ee1	INCIDENT_ASSIGNMENT	INCIDENT	786562ce-ade9-497c-bacd-00d18cd516e7	{"volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352", "volunteer_name": "vol1", "notes": null}	Dispatched by command center admin	2026-10-29 23:29:08.117809+05:30
35991850-60cc-42e1-96b8-858426fd8ec0	3ac3e365-5247-46b6-ab3b-ec4894222ee1	OPERATIONAL_PRIORITY_OVERRIDE	INCIDENT	786562ce-ade9-497c-bacd-00d18cd516e7	{"action_type": "OPERATIONAL_PRIORITY_OVERRIDE", "previous_priority": "CRITICAL", "new_priority": "HIGH", "citizen_severity": "CRITICAL", "ai_suggested_severity": "CRITICAL", "ai_confidence": 1.0}	verified with citizen	2026-10-29 23:29:33.634786+05:30
5b96ce67-8d79-47f2-aa0b-80b24b0106d7	3ac3e365-5247-46b6-ab3b-ec4894222ee1	USER_STATUS_UPDATE	USER	1b0d338b-dcc6-469a-8a07-91fc866d650c	{"old_is_active": true, "new_is_active": false}	Account status toggled by admin command center	2026-10-29 23:29:55.512782+05:30
be1dfc49-a04d-42d7-9da7-2cf098ca236d	3ac3e365-5247-46b6-ab3b-ec4894222ee1	VOLUNTEER_AVAILABILITY_OVERRIDE	VOLUNTEER	53905c21-119a-4026-888d-bbda87dbb352	{"old_is_available": true, "new_is_available": false}	Availability overridden by command center administrator	2026-10-30 11:57:54.163454+05:30
e0f4ee27-a650-4acf-b5a2-5a1b28236e6f	3ac3e365-5247-46b6-ab3b-ec4894222ee1	VOLUNTEER_AVAILABILITY_OVERRIDE	VOLUNTEER	0064a649-44a9-4d41-ab90-308a50e0453d	{"old_is_available": false, "new_is_available": true}	Availability overridden by command center administrator	2026-10-30 11:57:57.985649+05:30
add713a4-4c04-4cdf-b753-274a1888067f	3ac3e365-5247-46b6-ab3b-ec4894222ee1	INCIDENT_STATUS_OVERRIDE	INCIDENT	dd02e9a4-8240-4151-b081-e23c27628265	{"old_status": "ASSIGNED", "new_status": "RESOLVED"}	Status updated via admin command center	2026-10-30 11:59:08.951089+05:30
2e78e625-c4b8-4bf2-8c36-a92791a0c0ef	3ac3e365-5247-46b6-ab3b-ec4894222ee1	INCIDENT_STATUS_OVERRIDE	INCIDENT	75691c05-46db-4de8-82c6-dfc49a51f73b	{"old_status": "ASSIGNED", "new_status": "RESOLVED"}	Status updated via admin command center	2026-10-30 11:59:22.892705+05:30
77cb4d73-08aa-4ede-a584-2e891f602d83	3ac3e365-5247-46b6-ab3b-ec4894222ee1	INCIDENT_STATUS_OVERRIDE	INCIDENT	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	{"old_status": "ASSIGNED", "new_status": "RESOLVED"}	Status updated via admin command center	2026-10-30 11:59:37.693813+05:30
\.


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.alembic_version (version_num) FROM stdin;
11602256a128
\.


--
-- Data for Name: device_tokens; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.device_tokens (id, user_id, token, platform, created_at, updated_at) FROM stdin;
d269bb3a-5313-4759-9085-a2cb3b19f061	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	eLR8goqvRYyPArgB4VbPqs:APA91bEkWzcw_0z6p2JMWWI_xTHCSrof-9XrGWN6YzJdHyqTX_WUJTDMRgGnR4aw0azK1FvUy74mIzWWwGn-U0q-2C808n9lDG4aebngOHwWNfntdBe5wWg	ANDROID	2026-10-29 10:33:22.772385+05:30	2026-10-30 10:41:12.274737+05:30
1e52de2c-107b-416f-815c-e68d41b41a19	d3e8f880-62cd-4a76-b047-7d2e2541bea5	dWiWO3QfTWqaAYZMUoXK-G:APA91bERil1ZqZ5Lr5epnvq6DmKPphx4-WKcQP7aAjDG0ztVFmqZS5teKYoEgt3UW76LL1Y28Igc-hgYXKtX1JJ5jDbIdJn4gwTDQ-ux9HNTYdenwi3sy00	ANDROID	2026-10-29 10:31:58.24183+05:30	2026-10-30 10:41:39.589468+05:30
\.


--
-- Data for Name: emergency_contacts; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.emergency_contacts (id, user_id, name, phone_number, relationship, created_at, updated_at) FROM stdin;
b2213a10-193d-49f8-b43c-b3ba67d63b29	d3e8f880-62cd-4a76-b047-7d2e2541bea5	cit2	2323232323	Friend	2026-10-28 23:43:59.473372+05:30	2026-10-28 23:43:59.473376+05:30
b9e86a06-6b3a-4c3e-9b1f-f87b8454dd6e	d3e8f880-62cd-4a76-b047-7d2e2541bea5	vol2	6767676767	friend	2026-10-29 23:11:04.712458+05:30	2026-10-29 23:11:04.712462+05:30
d0ec48d8-8ebb-457c-9aec-0c5c858bf0b4	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	cit2	2323232323	family	2026-10-29 23:14:44.043699+05:30	2026-10-29 23:14:44.043701+05:30
\.


--
-- Data for Name: incident_assignments; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.incident_assignments (id, incident_id, volunteer_id, status, notes, assigned_at, responded_at, completed_at, created_at, updated_at) FROM stdin;
be58fdcd-796b-41d5-9bb7-d810680e61c8	1a5f0387-9681-48d8-b55d-944413b8d68a	53905c21-119a-4026-888d-bbda87dbb352	IN_PROGRESS	\N	2026-10-29 10:33:49.785998+05:30	2026-10-29 10:34:08.483+05:30	\N	2026-10-29 10:33:49.815942+05:30	2026-10-29 10:34:08.526216+05:30
59668804-8843-4075-80c5-f0fbb6524d2b	ff52d0b5-1865-4fee-b2d7-504679e88cf7	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-29 10:35:04.194078+05:30	2026-10-29 10:35:18.924144+05:30	2026-10-29 10:35:22.425639+05:30	2026-10-29 10:35:04.205587+05:30	2026-10-29 10:35:22.457404+05:30
68675909-a352-482d-8878-56aa5ffb84c5	786562ce-ade9-497c-bacd-00d18cd516e7	53905c21-119a-4026-888d-bbda87dbb352	ASSIGNED	\N	2026-10-29 23:29:08.153096+05:30	\N	\N	2026-10-29 23:29:08.153125+05:30	2026-10-29 23:29:08.153132+05:30
d9ab5c92-f1a2-4202-9182-dc1479969f4f	6e78fc9b-0eb0-4909-898a-763cdf173389	53905c21-119a-4026-888d-bbda87dbb352	ACCEPTED	\N	2026-10-30 11:32:13.900298+05:30	\N	\N	2026-10-30 11:32:13.902287+05:30	2026-10-30 11:32:13.90229+05:30
ac45bb19-4576-49ee-bc1f-e9fcb5e6ed1a	dd02e9a4-8240-4151-b081-e23c27628265	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-30 10:58:41.353992+05:30	\N	2026-10-30 11:59:08.943145+05:30	2026-10-30 10:58:41.357173+05:30	2026-10-30 11:59:08.95996+05:30
1a983c43-1b52-4b65-8768-b18670f059e4	7954318d-e13e-4f7f-b370-f1971b671be8	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-29 11:26:57.524087+05:30	2026-10-29 11:26:59.211597+05:30	2026-10-29 11:27:09.668169+05:30	2026-10-29 11:26:57.539419+05:30	2026-10-29 11:27:09.7011+05:30
9db9b7c7-c484-4a32-8ad5-c5652802bff5	7404a733-5752-4cd1-9106-dd301fb3487d	53905c21-119a-4026-888d-bbda87dbb352	IN_PROGRESS	\N	2026-10-28 23:43:59.989952+05:30	2026-10-28 23:44:00.047915+05:30	\N	2026-10-28 23:43:59.993069+05:30	2026-10-28 23:44:00.052853+05:30
f73fed39-fae2-4b35-9e29-fbd21fadd84c	45f5a690-a19b-46c9-b619-42d30dc620a4	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-29 23:13:19.375537+05:30	2026-10-29 23:13:29.587436+05:30	2026-10-29 23:13:53.123489+05:30	2026-10-29 23:13:19.380446+05:30	2026-10-29 23:13:53.130847+05:30
2c9a1918-f12b-4f59-8fec-922eba24768f	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	0064a649-44a9-4d41-ab90-308a50e0453d	COMPLETED	\N	2026-10-28 23:44:00.078696+05:30	2026-10-28 23:44:00.116349+05:30	2026-10-28 23:44:00.158272+05:30	2026-10-28 23:44:00.080016+05:30	2026-10-28 23:44:00.162286+05:30
d4708e67-6327-448b-8e90-265a3cf30d9b	d5c850f7-dde6-43a4-8816-165473934c33	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-28 23:44:00.240561+05:30	2026-10-28 23:44:00.278417+05:30	2026-10-28 23:44:00.317161+05:30	2026-10-28 23:44:00.242028+05:30	2026-10-28 23:44:00.321477+05:30
ac63669a-65e3-4927-9bec-e495052f0c58	71c2e77e-c64d-4cc7-a3dd-c2079e6de092	53905c21-119a-4026-888d-bbda87dbb352	ACCEPTED	\N	2026-10-30 11:29:44.207066+05:30	\N	\N	2026-10-30 11:29:44.209703+05:30	2026-10-30 11:29:44.209707+05:30
dff305db-e269-435b-9be5-5681a8e344b2	9ad79a59-64fa-4741-822d-41365ba805ba	53905c21-119a-4026-888d-bbda87dbb352	ACCEPTED	\N	2026-10-30 11:44:09.29088+05:30	\N	\N	2026-10-30 11:44:09.294167+05:30	2026-10-30 11:44:09.294171+05:30
c72996d2-b340-4d11-8ff4-95686204b026	c598a59a-3ac2-42aa-ac7f-66d4599cd927	0064a649-44a9-4d41-ab90-308a50e0453d	COMPLETED	\N	2026-10-28 23:44:00.364026+05:30	2026-10-28 23:44:00.40073+05:30	2026-10-28 23:44:00.441878+05:30	2026-10-28 23:44:00.365382+05:30	2026-10-28 23:44:00.445457+05:30
cfaa3776-1288-4050-80d2-e385fe5dffe3	75691c05-46db-4de8-82c6-dfc49a51f73b	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-30 10:56:53.938371+05:30	\N	2026-10-30 11:59:22.888253+05:30	2026-10-30 10:56:53.943321+05:30	2026-10-30 11:59:22.897946+05:30
27c02436-7a7d-4039-b8da-28ab5a067eeb	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-30 11:02:05.016657+05:30	\N	2026-10-30 11:59:37.688645+05:30	2026-10-30 11:02:05.020625+05:30	2026-10-30 11:59:37.700286+05:30
02166f71-cfb2-48c3-8880-c8093974b8e9	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	53905c21-119a-4026-888d-bbda87dbb352	COMPLETED	\N	2026-10-28 23:44:00.521521+05:30	2026-10-28 23:44:00.55892+05:30	2026-10-28 23:44:00.613039+05:30	2026-10-28 23:44:00.523439+05:30	2026-10-28 23:44:00.617243+05:30
9b549220-7839-4103-8254-06dc8c675f0a	5258b722-b474-4b8a-8e5d-beacb07c25a7	53905c21-119a-4026-888d-bbda87dbb352	IN_PROGRESS	\N	2026-10-30 12:01:47.17656+05:30	2026-10-30 12:02:05.915384+05:30	\N	2026-10-30 12:01:47.18975+05:30	2026-10-30 12:02:05.943716+05:30
f694eb3e-3a26-4c44-b804-d61759c23f46	9f1712c9-c7e1-403e-b7a9-0822ed15886d	53905c21-119a-4026-888d-bbda87dbb352	ACCEPTED	\N	2026-10-30 12:05:06.120322+05:30	\N	\N	2026-10-30 12:05:06.124215+05:30	2026-10-30 12:05:06.12422+05:30
\.


--
-- Data for Name: incident_media; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.incident_media (id, incident_id, uploader_id, media_type, file_url, file_name, file_size, created_at, content_type, ai_predicted_category, ai_confidence, ai_status, ai_processed_at, ai_error) FROM stdin;
e05a5666-7a75-4197-88fa-d99519c3d3d0	45f5a690-a19b-46c9-b619-42d30dc620a4	d3e8f880-62cd-4a76-b047-7d2e2541bea5	IMAGE	/uploads/incidents/8ec759c3b6064871ba49a3d102a10854.jpg	scaled_e7998220-9562-4402-a92d-23beb6777f836276812567265378040.jpg	3746644	2026-10-29 23:12:09.449732+05:30	image/jpeg	\N	\N	UNAVAILABLE	2026-10-29 23:12:09.448213+05:30	AI inference is currently unavailable: No trained model weights configured. Classifier architecture is ready for trained model weights integration.
\.


--
-- Data for Name: incidents; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.incidents (id, title, description, incident_type, severity, status, latitude, longitude, address, reporter_id, created_at, updated_at, operational_priority, ai_suggested_severity, ai_severity_confidence, ai_severity_reasoning, ai_severity_factors, ai_severity_status, ai_severity_processed_at, estimated_volunteers_needed, dispatched_volunteers_count, volunteer_matching_status, volunteer_matching_metadata) FROM stdin;
75691c05-46db-4de8-82c6-dfc49a51f73b	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	21.2235122	72.8777380	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 10:56:11.973353+05:30	2026-10-30 11:59:22.895347+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 10:56:11.972391+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
a9069dc5-44d9-4c03-9c1d-51296084daba	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	PENDING	21.2235858	72.8779660	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 11:11:17.992422+05:30	2026-10-30 11:11:18.010919+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 11:11:17.991686+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
6e78fc9b-0eb0-4909-898a-763cdf173389	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	ASSIGNED	21.2235391	72.8778700	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 11:31:23.812288+05:30	2026-10-30 11:32:13.900785+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 11:31:23.811306+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
dd02e9a4-8240-4151-b081-e23c27628265	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	21.2235254	72.8777950	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 10:55:06.415904+05:30	2026-10-30 11:59:08.956658+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 10:55:06.414285+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
9f1712c9-c7e1-403e-b7a9-0822ed15886d	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	ASSIGNED	21.2235244	72.8777926	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 12:04:57.662056+05:30	2026-10-30 12:05:06.120787+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 12:04:57.660811+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
1a5f0387-9681-48d8-b55d-944413b8d68a	Major multi-story commercial complex structural collapse	3 floors collapsed, multiple people trapped inside under concrete slabs with debris blocking exit	BUILDING_COLLAPSE	CRITICAL	IN_PROGRESS	12.9750000	77.5960000	Commercial Plaza, MG Road, Bengaluru	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-28 23:43:59.717751+05:30	2026-10-29 10:34:08.516072+05:30	CRITICAL	CRITICAL	0.9	Immediate life threat identified (trapped). Critical hazard safeguard engaged.	["trapped_occupants"]	SUCCESS	2026-10-28 23:43:59.717333+05:30	9	2	SUCCESS	{"target_count": 9, "matched_count": 2, "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity; +2 for BUILDING_COLLAPSE category; +1 for active risk clusters (ENTRAPMENT) -> 9 volunteers requested.", "risk_modifier": 1, "category_modifier": 2, "estimated_volunteers": 9, "matched_risk_clusters": ["ENTRAPMENT"]}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.35, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 1.88, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
71c2e77e-c64d-4cc7-a3dd-c2079e6de092	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	ASSIGNED	21.2235111	72.8777374	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 11:29:28.609625+05:30	2026-10-30 11:29:44.207667+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 11:29:28.609059+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
7404a733-5752-4cd1-9106-dd301fb3487d	Chemical warehouse massive fire outbreak	Flames spreading rapidly through solvent storage with toxic black fumes and sparking cables	FIRE	HIGH	IN_PROGRESS	12.9700000	77.5900000	Industrial Area Shed 4, Bengaluru	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	2026-10-28 23:43:59.765829+05:30	2026-10-28 23:44:00.051408+05:30	HIGH	HIGH	0.8	Identified hazard indicators: heavy fire smoke.	["heavy_fire_smoke"]	SUCCESS	2026-10-28 23:43:59.765407+05:30	6	2	SUCCESS	{"target_count": 6, "matched_count": 2, "demand_breakdown": {"base_count": 4, "explanation": "Base 4 for HIGH severity; +1 for FIRE category; +1 for active risk clusters (ACTIVE_HAZARD) -> 6 volunteers requested.", "risk_modifier": 1, "category_modifier": 1, "estimated_volunteers": 6, "matched_risk_clusters": ["ACTIVE_HAZARD"]}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.59, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 2.73, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
80b77cd4-cb06-4ae4-aeeb-b44284a716bb	Severe flash flood submerging road underpass	Monsoon water logging reaching 4 feet, multiple vehicles stalled and passengers stranded	FLOOD	MEDIUM	RESOLVED	12.9650000	77.6000000	Richmond Circle Underpass, Bengaluru	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-28 23:43:59.812204+05:30	2026-10-28 23:44:00.161104+05:30	MEDIUM	MEDIUM	0.78	Standard assessment based on FLOOD incident baseline.	[]	SUCCESS	2026-10-28 23:43:59.811748+05:30	3	2	SUCCESS	{"target_count": 3, "matched_count": 2, "demand_breakdown": {"base_count": 2, "explanation": "Base 2 for MEDIUM severity; +1 for FLOOD category -> 3 volunteers requested.", "risk_modifier": 0, "category_modifier": 1, "estimated_volunteers": 3, "matched_risk_clusters": []}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.95, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 2.47, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
c29bf557-b71c-4c96-8dc5-6c509a91c550	Vandalism and physical brawl in public alley	Group of youths damaging street lamps and engaging in physical altercation	CRIME	LOW	RESOLVED	12.9780000	77.5920000	Commercial Street North Lane, Bengaluru	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	2026-10-28 23:43:59.855943+05:30	2026-10-28 23:44:00.201366+05:30	LOW	LOW	0.75	Standard assessment based on CRIME incident baseline.	[]	SUCCESS	2026-10-28 23:43:59.855256+05:30	1	1	SUCCESS	{"target_count": 1, "matched_count": 1, "demand_breakdown": {"base_count": 1, "explanation": "Base 1 for LOW severity -> 1 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 1, "matched_risk_clusters": []}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.74, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}], "fallback_extended_radius_used": false}
9ad79a59-64fa-4741-822d-41365ba805ba	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	ASSIGNED	21.2235128	72.8777409	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 11:31:43.182319+05:30	2026-10-30 11:44:09.291883+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 11:31:43.181823+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
d5c850f7-dde6-43a4-8816-165473934c33	Critical cardiac arrest at metro concourse	Elderly commuter collapsed unconscious without pulse, bystander CPR initiated	MEDICAL_EMERGENCY	HIGH	RESOLVED	12.9730000	77.5970000	Cubbon Park Metro Station Concourse, Bengaluru	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-28 23:43:59.894131+05:30	2026-10-28 23:44:00.320376+05:30	HIGH	MEDIUM	0.78	Standard assessment based on MEDICAL_EMERGENCY incident baseline.	[]	SUCCESS	2026-10-28 23:43:59.893693+05:30	5	2	SUCCESS	{"target_count": 5, "matched_count": 2, "demand_breakdown": {"base_count": 4, "explanation": "Base 4 for HIGH severity; +1 for MEDICAL_EMERGENCY category -> 5 volunteers requested.", "risk_modifier": 0, "category_modifier": 1, "estimated_volunteers": 5, "matched_risk_clusters": []}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.24, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 1.94, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
5258b722-b474-4b8a-8e5d-beacb07c25a7	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	IN_PROGRESS	21.2235585	72.8778752	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 12:01:37.028975+05:30	2026-10-30 12:02:05.939275+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 12:01:37.025366+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
c598a59a-3ac2-42aa-ac7f-66d4599cd927	Head-on collision between SUV and auto-rickshaw	Severe vehicular collision with passenger entrapment, fuel leaking on highway flyover	ROAD_ACCIDENT	CRITICAL	RESOLVED	12.9680000	77.6050000	Hosur Road Elevated Flyover, Bengaluru	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	2026-10-28 23:43:59.937794+05:30	2026-10-28 23:44:00.444546+05:30	CRITICAL	HIGH	0.8	Identified hazard indicators: traffic highway pileup, moderate collision.	["traffic_highway_pileup", "moderate_collision"]	SUCCESS	2026-10-28 23:43:59.937272+05:30	6	2	SUCCESS	{"target_count": 6, "matched_count": 2, "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 1.17, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 1.97, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
c82046f2-86bc-4385-9f70-8c04a8f105fb	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	12.9716000	77.5946000	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-28 23:43:59.555242+05:30	2026-10-28 23:44:00.48281+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-28 23:43:59.553778+05:30	6	2	SUCCESS	{"target_count": 6, "matched_count": 2, "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.06, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 2.24, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
0fcf5ecb-81d5-4cca-8321-e122a92f9b73	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	12.9718000	77.5948000	\N	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	2026-10-28 23:43:59.666122+05:30	2026-10-28 23:44:00.616297+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-28 23:43:59.665633+05:30	6	2	SUCCESS	{"target_count": 6, "matched_count": 2, "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}, "search_radius_km": 15.0, "anonymized_candidates": [{"rank": 1, "distance_km": 0.03, "volunteer_id": "53905c21-119a-4026-888d-bbda87dbb352"}, {"rank": 2, "distance_km": 2.21, "volunteer_id": "0064a649-44a9-4d41-ab90-308a50e0453d"}], "fallback_extended_radius_used": false}
ff52d0b5-1865-4fee-b2d7-504679e88cf7	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	21.2235117	72.8777456	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-29 10:35:00.084747+05:30	2026-10-29 10:35:22.448595+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-29 10:35:00.075223+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No volunteers found within default (15.0 km) or extended (30.0 km) radius", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
fda156c2-ba30-4206-a4cd-25878f8d9b18	fire	\N	FIRE	HIGH	PENDING	21.2235118	72.8777455	\N	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	2026-10-29 10:36:20.740378+05:30	2026-10-29 10:36:20.798341+05:30	HIGH	MEDIUM	0.78	Standard assessment based on FIRE incident baseline.	[]	SUCCESS	2026-10-29 10:36:20.738526+05:30	5	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No volunteers found within default (15.0 km) or extended (30.0 km) radius", "demand_breakdown": {"base_count": 4, "explanation": "Base 4 for HIGH severity; +1 for FIRE category -> 5 volunteers requested.", "risk_modifier": 0, "category_modifier": 1, "estimated_volunteers": 5, "matched_risk_clusters": []}}
7954318d-e13e-4f7f-b370-f1971b671be8	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	21.2235117	72.8777455	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-29 11:26:39.756595+05:30	2026-10-29 11:27:09.692793+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-29 11:26:39.746917+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No volunteers found within default (15.0 km) or extended (30.0 km) radius", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
45f5a690-a19b-46c9-b619-42d30dc620a4	fire in building	\N	\N	MEDIUM	RESOLVED	21.1753801	72.8657093	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-29 23:12:06.194009+05:30	2026-10-29 23:13:53.128846+05:30	MEDIUM	LOW	0.75	Standard assessment based on general incident baseline.	[]	SUCCESS	2026-10-29 23:12:06.193448+05:30	2	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No volunteers found within default (15.0 km) or extended (30.0 km) radius", "demand_breakdown": {"base_count": 2, "explanation": "Base 2 for MEDIUM severity -> 2 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 2, "matched_risk_clusters": []}}
786562ce-ade9-497c-bacd-00d18cd516e7	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	ASSIGNED	21.1753820	72.8657082	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-29 23:10:35.644582+05:30	2026-10-29 23:29:33.643017+05:30	HIGH	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-29 23:10:35.622675+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No volunteers found within default (15.0 km) or extended (30.0 km) radius", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	SOS Alert	Emergency SOS triggered	OTHER	CRITICAL	RESOLVED	21.2235530	72.8778562	\N	d3e8f880-62cd-4a76-b047-7d2e2541bea5	2026-10-30 10:49:01.852867+05:30	2026-10-30 11:59:37.698283+05:30	CRITICAL	CRITICAL	1	Critical priority automatically assigned for emergency SOS dispatch.	["sos_emergency_trigger"]	SUCCESS	2026-10-30 10:49:01.850426+05:30	6	0	NO_VOLUNTEERS_IN_RADIUS	{"reason": "No active on-duty volunteers with fresh coordinates", "demand_breakdown": {"base_count": 6, "explanation": "Base 6 for CRITICAL severity -> 6 volunteers requested.", "risk_modifier": 0, "category_modifier": 0, "estimated_volunteers": 6, "matched_risk_clusters": []}}
\.


--
-- Data for Name: notifications; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.notifications (id, user_id, incident_id, notification_type, title, message, is_read, created_at) FROM stdin;
b8330577-6119-4549-83e2-df87a4d4496b	d3e8f880-62cd-4a76-b047-7d2e2541bea5	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'Major multi-story commercial complex structural collapse'.	f	2026-10-29 10:33:49.872912+05:30
88b61344-9730-4fb7-9766-59291388f323	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'Major multi-story commercial complex structural collapse'.	f	2026-10-29 10:33:49.927174+05:30
3972411d-33f6-4c05-9606-f8af41240954	d3e8f880-62cd-4a76-b047-7d2e2541bea5	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Major multi-story commercial complex structural collapse' status has been updated to IN_PROGRESS.	f	2026-10-29 10:34:08.537962+05:30
9bfb214b-f1d9-4386-b6c1-aec4e1bdc50f	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Major multi-story commercial complex structural collapse' status has been updated to IN_PROGRESS.	f	2026-10-29 10:34:08.551637+05:30
b6bf8322-7acf-44be-89b4-231bf7eb5292	d3e8f880-62cd-4a76-b047-7d2e2541bea5	ff52d0b5-1865-4fee-b2d7-504679e88cf7	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-29 10:35:04.221887+05:30
91d18a88-90bb-4807-b5a8-3d106be0db6a	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	ff52d0b5-1865-4fee-b2d7-504679e88cf7	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-29 10:35:04.232087+05:30
baa150fe-b945-481a-9b53-ab396e7784d8	d3e8f880-62cd-4a76-b047-7d2e2541bea5	ff52d0b5-1865-4fee-b2d7-504679e88cf7	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-29 10:35:18.971805+05:30
14d99992-90b6-4058-aabf-5ae2c35ef475	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	ff52d0b5-1865-4fee-b2d7-504679e88cf7	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-29 10:35:18.982884+05:30
bb4f22dd-bd3e-4abc-9dbf-3de02166d147	d3e8f880-62cd-4a76-b047-7d2e2541bea5	ff52d0b5-1865-4fee-b2d7-504679e88cf7	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	f	2026-10-29 10:35:22.467127+05:30
fbd7fbaa-3f2a-431b-b9e1-75a6621a5375	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	ff52d0b5-1865-4fee-b2d7-504679e88cf7	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	f	2026-10-29 10:35:22.476937+05:30
fca59085-ce11-4a13-861d-8bfe0d8db4a5	d3e8f880-62cd-4a76-b047-7d2e2541bea5	7954318d-e13e-4f7f-b370-f1971b671be8	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-29 11:26:39.782923+05:30
36f2a21a-11a3-475e-8d6d-3926f8a68af5	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	7954318d-e13e-4f7f-b370-f1971b671be8	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-29 11:26:39.892311+05:30
db967c98-6b31-4282-b9a4-b90dc7e3cb3f	1b0d338b-dcc6-469a-8a07-91fc866d650c	7954318d-e13e-4f7f-b370-f1971b671be8	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-29 11:26:39.902911+05:30
0dc23cfb-5675-4db3-b95b-ebf0c3fc2c11	d3e8f880-62cd-4a76-b047-7d2e2541bea5	7954318d-e13e-4f7f-b370-f1971b671be8	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	f	2026-10-29 11:27:09.709906+05:30
95f31f0e-93d5-4ae3-92bf-a5264e60054a	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	7954318d-e13e-4f7f-b370-f1971b671be8	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	f	2026-10-29 11:27:09.720693+05:30
f4a7620a-f2ae-40e1-a75b-e985a4a5be57	d3e8f880-62cd-4a76-b047-7d2e2541bea5	786562ce-ade9-497c-bacd-00d18cd516e7	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-29 23:10:35.991285+05:30
25eb7d77-5fa6-4079-8681-d6092efb04d2	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	786562ce-ade9-497c-bacd-00d18cd516e7	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.1754, 72.8657). Immediate response required.	f	2026-10-29 23:10:36.420578+05:30
004929a1-a18e-4661-a09f-ca7ee43ea0b3	1b0d338b-dcc6-469a-8a07-91fc866d650c	786562ce-ade9-497c-bacd-00d18cd516e7	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.1754, 72.8657). Immediate response required.	f	2026-10-29 23:10:36.442813+05:30
c486c2da-480a-44f3-8cc4-6cff93ce1916	d3e8f880-62cd-4a76-b047-7d2e2541bea5	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'fire in building'.	f	2026-10-29 23:13:19.45254+05:30
00dda01a-d84f-428e-a726-eb9d8082a871	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'fire in building'.	f	2026-10-29 23:13:19.4559+05:30
69a28149-8235-4d4e-a47c-9309b212f264	d3e8f880-62cd-4a76-b047-7d2e2541bea5	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'fire in building' status has been updated to IN_PROGRESS.	f	2026-10-29 23:13:29.597271+05:30
66708aaa-8740-44d4-89a1-28d3ccf4d4b8	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'fire in building' status has been updated to IN_PROGRESS.	f	2026-10-29 23:13:29.599844+05:30
062fc82a-ec19-4638-9dc2-8034c0ae494f	d3e8f880-62cd-4a76-b047-7d2e2541bea5	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'fire in building' status has been updated to RESOLVED.	f	2026-10-29 23:13:53.133041+05:30
8e26cc73-e89c-41aa-a475-0e32d55572ac	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'fire in building' status has been updated to RESOLVED.	f	2026-10-29 23:13:53.135498+05:30
704e5a85-5577-4be4-bb97-b45b88d07a25	d3e8f880-62cd-4a76-b047-7d2e2541bea5	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 10:49:01.98552+05:30
608c3be8-6394-418a-b64a-29de0e1f60a8	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2236, 72.8779). Immediate response required.	f	2026-10-30 10:49:02.05765+05:30
d359b02b-0d9b-4b32-8ba5-f5e22377e5c9	d3e8f880-62cd-4a76-b047-7d2e2541bea5	75691c05-46db-4de8-82c6-dfc49a51f73b	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 10:56:53.983662+05:30
7ef86d1d-6a18-4fd9-8a5c-26c8d11019fb	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	75691c05-46db-4de8-82c6-dfc49a51f73b	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 10:56:53.985821+05:30
a9a64f1a-56b0-46a7-9d2c-e7dba702506d	d3e8f880-62cd-4a76-b047-7d2e2541bea5	dd02e9a4-8240-4151-b081-e23c27628265	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 10:58:41.380997+05:30
2b353c24-31d1-40d2-8ca7-82d4c643031c	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	dd02e9a4-8240-4151-b081-e23c27628265	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 10:58:41.384747+05:30
cfcba57e-8c2a-40db-8a30-c9dc7d637281	d3e8f880-62cd-4a76-b047-7d2e2541bea5	71c2e77e-c64d-4cc7-a3dd-c2079e6de092	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 11:29:44.21273+05:30
afeff423-65a0-4bf0-a5b7-6b5965904594	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	71c2e77e-c64d-4cc7-a3dd-c2079e6de092	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 11:29:44.215735+05:30
c343a8b7-70ba-486b-82c4-2a84652d637f	d3e8f880-62cd-4a76-b047-7d2e2541bea5	6e78fc9b-0eb0-4909-898a-763cdf173389	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 11:31:23.855637+05:30
8c2f8f57-7997-4baf-86a8-5334d39f2d6d	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	6e78fc9b-0eb0-4909-898a-763cdf173389	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8779). Immediate response required.	f	2026-10-30 11:31:23.863984+05:30
b8b3a7af-0281-4c5d-939a-4537b3b9a51a	d3e8f880-62cd-4a76-b047-7d2e2541bea5	6e78fc9b-0eb0-4909-898a-763cdf173389	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 11:32:13.904399+05:30
fb8bf019-bf40-47c3-bfd9-d7ea3d403f4b	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	6e78fc9b-0eb0-4909-898a-763cdf173389	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 11:32:13.90667+05:30
60cce5f5-617f-40a4-b1e7-d516d18f2c65	d3e8f880-62cd-4a76-b047-7d2e2541bea5	9ad79a59-64fa-4741-822d-41365ba805ba	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 11:44:09.298368+05:30
c96c3210-7a90-4eb5-9adf-bed39bf9a5d3	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	9ad79a59-64fa-4741-822d-41365ba805ba	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 11:44:09.302445+05:30
5e4e2423-160b-48f0-8782-c72d90278d12	d3e8f880-62cd-4a76-b047-7d2e2541bea5	75691c05-46db-4de8-82c6-dfc49a51f73b	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED by an administrator.	f	2026-10-30 11:59:22.8999+05:30
b222fa83-0cbc-4c4c-a315-1c47748ed8c9	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	75691c05-46db-4de8-82c6-dfc49a51f73b	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status updated to RESOLVED by an administrator.	f	2026-10-30 11:59:22.906666+05:30
38106d09-f50f-4afb-8f80-7a6f479165ca	d3e8f880-62cd-4a76-b047-7d2e2541bea5	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED by an administrator.	f	2026-10-30 11:59:37.702081+05:30
cd126868-d005-4a5f-8941-1fbcc84c5ae1	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status updated to RESOLVED by an administrator.	f	2026-10-30 11:59:37.725996+05:30
034a627f-66f8-4e4d-ae4c-913d641fca1c	d3e8f880-62cd-4a76-b047-7d2e2541bea5	ff52d0b5-1865-4fee-b2d7-504679e88cf7	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-29 10:35:00.145312+05:30
61215003-c1a3-4d88-a74b-0bbd7829f8e9	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	ff52d0b5-1865-4fee-b2d7-504679e88cf7	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-29 10:35:00.226284+05:30
2caca7c4-58fd-4493-bf3c-55baca6f3fb2	1b0d338b-dcc6-469a-8a07-91fc866d650c	ff52d0b5-1865-4fee-b2d7-504679e88cf7	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-29 10:35:00.238491+05:30
58584472-fce5-4557-858d-19ecfdf7a840	d3e8f880-62cd-4a76-b047-7d2e2541bea5	7954318d-e13e-4f7f-b370-f1971b671be8	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-29 11:26:57.553027+05:30
82a545f6-516d-4338-8503-c757ca084219	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	7954318d-e13e-4f7f-b370-f1971b671be8	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-29 11:26:57.565696+05:30
79d7780f-31b9-47d3-acc2-e31851a1af71	d3e8f880-62cd-4a76-b047-7d2e2541bea5	7954318d-e13e-4f7f-b370-f1971b671be8	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-29 11:26:59.262001+05:30
051c5ddc-d201-4d01-9cb5-36c965e17b70	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	7954318d-e13e-4f7f-b370-f1971b671be8	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-29 11:26:59.274443+05:30
a214e978-e92d-41c2-8f47-6e64d46d05a6	d3e8f880-62cd-4a76-b047-7d2e2541bea5	45f5a690-a19b-46c9-b619-42d30dc620a4	INCIDENT_CREATED	Incident Reported	Your incident report 'fire in building' has been registered.	f	2026-10-29 23:12:06.198637+05:30
21bb9c3f-1217-4f71-938a-ac653700070d	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	786562ce-ade9-497c-bacd-00d18cd516e7	INCIDENT_ASSIGNED	Emergency Incident Assigned	You have been assigned to incident 'SOS Alert' by an administrator.	f	2026-10-29 23:29:08.171472+05:30
7805093d-c949-4bd9-a574-2a2196f53eda	d3e8f880-62cd-4a76-b047-7d2e2541bea5	786562ce-ade9-497c-bacd-00d18cd516e7	INCIDENT_ASSIGNED	Responder Assigned	Volunteer 'vol1' has been assigned to your incident report.	f	2026-10-29 23:29:08.209025+05:30
a689ef68-90c0-4716-b3f2-0dec85f60b0f	d3e8f880-62cd-4a76-b047-7d2e2541bea5	dd02e9a4-8240-4151-b081-e23c27628265	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 10:55:06.424239+05:30
544dfecf-9cd8-4645-85a3-7f46e87cf139	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	dd02e9a4-8240-4151-b081-e23c27628265	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8778). Immediate response required.	f	2026-10-30 10:55:06.456797+05:30
121c6080-f3cd-4be0-9709-a272b2a8af56	d3e8f880-62cd-4a76-b047-7d2e2541bea5	75691c05-46db-4de8-82c6-dfc49a51f73b	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 10:56:11.979128+05:30
07d083aa-fec0-4b26-b00f-8fa6a055d6cb	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	75691c05-46db-4de8-82c6-dfc49a51f73b	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-30 10:56:11.988792+05:30
c198525e-2c62-469b-85e2-fbded930895f	d3e8f880-62cd-4a76-b047-7d2e2541bea5	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 11:02:05.044513+05:30
9eb6451e-24f1-4f2e-9cb9-2b6cd9c8ad1c	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	8fce280f-3ca0-4bfe-a7dc-66b31747ea1a	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 11:02:05.046984+05:30
0d81e909-46a1-4312-a09e-a167b9067e60	d3e8f880-62cd-4a76-b047-7d2e2541bea5	a9069dc5-44d9-4c03-9c1d-51296084daba	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 11:11:17.99586+05:30
2123f59f-d9de-4153-9f4c-6dea54eb45c4	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	a9069dc5-44d9-4c03-9c1d-51296084daba	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2236, 72.8780). Immediate response required.	f	2026-10-30 11:11:18.001974+05:30
7738eb87-62ec-4757-8e02-2a0d3063fe3a	d3e8f880-62cd-4a76-b047-7d2e2541bea5	71c2e77e-c64d-4cc7-a3dd-c2079e6de092	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 11:29:28.64263+05:30
d3b5bbf3-eace-42ff-9b68-05068337fa5d	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	71c2e77e-c64d-4cc7-a3dd-c2079e6de092	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-30 11:29:28.651715+05:30
f19d07b2-a1a9-443f-9668-39aaebfb3661	d3e8f880-62cd-4a76-b047-7d2e2541bea5	9ad79a59-64fa-4741-822d-41365ba805ba	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 11:31:43.185929+05:30
03dca1d2-590e-41da-a6d3-b327fe1d33e4	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	9ad79a59-64fa-4741-822d-41365ba805ba	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8777). Immediate response required.	f	2026-10-30 11:31:43.192004+05:30
7e04ba3f-7f94-4cb7-9d91-74a6e0343edf	d3e8f880-62cd-4a76-b047-7d2e2541bea5	dd02e9a4-8240-4151-b081-e23c27628265	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED by an administrator.	f	2026-10-30 11:59:08.962819+05:30
437402e5-d52f-4bf8-a9d7-0d6f5d6fed39	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	dd02e9a4-8240-4151-b081-e23c27628265	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status updated to RESOLVED by an administrator.	f	2026-10-30 11:59:08.970071+05:30
02521fc7-4b06-4c38-af86-62c5d297e089	d3e8f880-62cd-4a76-b047-7d2e2541bea5	c82046f2-86bc-4385-9f70-8c04a8f105fb	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-28 23:43:59.561496+05:30
3be15e67-5228-4ee6-b9bc-8d254da45202	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c82046f2-86bc-4385-9f70-8c04a8f105fb	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (12.9716, 77.5946). Immediate response required.	f	2026-10-28 23:43:59.569244+05:30
32f55dee-2050-4267-b1bf-22a3c71cf073	1b0d338b-dcc6-469a-8a07-91fc866d650c	c82046f2-86bc-4385-9f70-8c04a8f105fb	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (12.9716, 77.5946). Immediate response required.	f	2026-10-28 23:43:59.571526+05:30
f728906e-9510-4b8a-b23e-2c326526d46f	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	c82046f2-86bc-4385-9f70-8c04a8f105fb	SOS_ALERT	EMERGENCY SOS ALERT	Urgent: Emergency SOS alert triggered at (12.9716, 77.5946). Immediate response required.	f	2026-10-28 23:43:59.581173+05:30
1384cdac-b501-4d1f-8b5d-b55d3e88ee0b	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-28 23:43:59.667402+05:30
77c903c2-991d-4609-95d9-d25465d6dc8f	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	SOS_ALERT	EMERGENCY SOS ALERT	Urgent: Emergency SOS alert triggered at (12.9718, 77.5948). Immediate response required.	f	2026-10-28 23:43:59.674583+05:30
1c11cb1f-d94e-443a-87fd-4648840d44e3	1b0d338b-dcc6-469a-8a07-91fc866d650c	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	SOS_ALERT	EMERGENCY SOS ALERT	Urgent: Emergency SOS alert triggered at (12.9718, 77.5948). Immediate response required.	f	2026-10-28 23:43:59.675911+05:30
d6407d5e-c017-4a40-b44c-4ddd48755a90	d3e8f880-62cd-4a76-b047-7d2e2541bea5	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_CREATED	Incident Reported	Your incident report 'Major multi-story commercial complex structural collapse' has been registered.	f	2026-10-28 23:43:59.719849+05:30
c733f425-3e20-46c9-a40b-ff6d6399c55a	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_CREATED	Emergency Assistance Needed	New BUILDING_COLLAPSE incident nearby: 'Major multi-story commercial complex structural collapse'. Assistance requested.	f	2026-10-28 23:43:59.727718+05:30
ced3b666-ea15-4ed8-b6f1-58cf8d73f25d	1b0d338b-dcc6-469a-8a07-91fc866d650c	1a5f0387-9681-48d8-b55d-944413b8d68a	INCIDENT_CREATED	Emergency Assistance Needed	New BUILDING_COLLAPSE incident nearby: 'Major multi-story commercial complex structural collapse'. Assistance requested.	f	2026-10-28 23:43:59.728991+05:30
898b6336-6491-4a87-bcd3-74be1c25293a	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_CREATED	Incident Reported	Your incident report 'Chemical warehouse massive fire outbreak' has been registered.	f	2026-10-28 23:43:59.767215+05:30
c50f39dd-aa2b-4c71-af14-648d4c812f30	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_CREATED	Emergency Assistance Needed	New FIRE incident nearby: 'Chemical warehouse massive fire outbreak'. Assistance requested.	f	2026-10-28 23:43:59.773206+05:30
93ff88df-d43a-4291-8e9a-f447c8bc8866	1b0d338b-dcc6-469a-8a07-91fc866d650c	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_CREATED	Emergency Assistance Needed	New FIRE incident nearby: 'Chemical warehouse massive fire outbreak'. Assistance requested.	f	2026-10-28 23:43:59.774677+05:30
9617591f-83e4-4329-abe3-eccb5ac0f9a0	d3e8f880-62cd-4a76-b047-7d2e2541bea5	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_CREATED	Incident Reported	Your incident report 'Severe flash flood submerging road underpass' has been registered.	f	2026-10-28 23:43:59.813493+05:30
c21de337-9bf7-4fd5-900d-be5b1b331ab5	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_CREATED	Emergency Assistance Needed	New FLOOD incident nearby: 'Severe flash flood submerging road underpass'. Assistance requested.	f	2026-10-28 23:43:59.818496+05:30
f363a565-ecbb-407d-922e-2afaa805c4d5	1b0d338b-dcc6-469a-8a07-91fc866d650c	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_CREATED	Emergency Assistance Needed	New FLOOD incident nearby: 'Severe flash flood submerging road underpass'. Assistance requested.	f	2026-10-28 23:43:59.819929+05:30
9074ab0c-1090-40f7-92a1-493da49e6fdc	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c29bf557-b71c-4c96-8dc5-6c509a91c550	INCIDENT_CREATED	Incident Reported	Your incident report 'Vandalism and physical brawl in public alley' has been registered.	f	2026-10-28 23:43:59.857509+05:30
863b7ce2-fb25-4671-b868-72b12e3d6ac3	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	c29bf557-b71c-4c96-8dc5-6c509a91c550	INCIDENT_CREATED	Emergency Assistance Needed	New CRIME incident nearby: 'Vandalism and physical brawl in public alley'. Assistance requested.	f	2026-10-28 23:43:59.862482+05:30
ac7080cb-780e-4828-bbf7-b3a516c9f138	d3e8f880-62cd-4a76-b047-7d2e2541bea5	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_CREATED	Incident Reported	Your incident report 'Critical cardiac arrest at metro concourse' has been registered.	f	2026-10-28 23:43:59.895381+05:30
4567b1ee-7491-4009-87d8-c3096ae5b79b	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_CREATED	Emergency Assistance Needed	New MEDICAL_EMERGENCY incident nearby: 'Critical cardiac arrest at metro concourse'. Assistance requested.	f	2026-10-28 23:43:59.900008+05:30
bb755ec6-5485-4add-8663-fecd0b6a20bf	1b0d338b-dcc6-469a-8a07-91fc866d650c	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_CREATED	Emergency Assistance Needed	New MEDICAL_EMERGENCY incident nearby: 'Critical cardiac arrest at metro concourse'. Assistance requested.	f	2026-10-28 23:43:59.901122+05:30
e8c3d79d-610f-4efe-9e3c-82cfc311d841	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_CREATED	Incident Reported	Your incident report 'Head-on collision between SUV and auto-rickshaw' has been registered.	f	2026-10-28 23:43:59.939517+05:30
99eb5d46-8d70-4d08-84fa-ee9b49a0fa13	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_CREATED	Emergency Assistance Needed	New ROAD_ACCIDENT incident nearby: 'Head-on collision between SUV and auto-rickshaw'. Assistance requested.	f	2026-10-28 23:43:59.944447+05:30
5ede6ee0-9fc8-4189-b163-913cf7354036	1b0d338b-dcc6-469a-8a07-91fc866d650c	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_CREATED	Emergency Assistance Needed	New ROAD_ACCIDENT incident nearby: 'Head-on collision between SUV and auto-rickshaw'. Assistance requested.	f	2026-10-28 23:43:59.945466+05:30
ce6d88b1-1cac-4d7b-91ad-d8b5e4463f27	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'Chemical warehouse massive fire outbreak'.	f	2026-10-28 23:43:59.994851+05:30
761a5cb0-b657-4820-8d2c-3e577ea1ecb3	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'Chemical warehouse massive fire outbreak'.	f	2026-10-28 23:43:59.995924+05:30
15eded76-7a81-4458-93fe-1072ac921032	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Chemical warehouse massive fire outbreak' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.053955+05:30
e9dbc54f-2d7f-4a53-bad3-b8f9861108a4	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	7404a733-5752-4cd1-9106-dd301fb3487d	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Chemical warehouse massive fire outbreak' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.055517+05:30
99678eff-8b0e-463d-904e-de1d447c9279	d3e8f880-62cd-4a76-b047-7d2e2541bea5	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'Severe flash flood submerging road underpass'.	f	2026-10-28 23:44:00.08124+05:30
496b1c76-2ed7-4103-a198-d3bb8ea735e7	1b0d338b-dcc6-469a-8a07-91fc866d650c	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'Severe flash flood submerging road underpass'.	f	2026-10-28 23:44:00.082244+05:30
bae5bf7d-e14a-40bb-81d4-525ab344913a	d3e8f880-62cd-4a76-b047-7d2e2541bea5	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Severe flash flood submerging road underpass' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.12166+05:30
0722ab75-3f69-4a18-8a88-9f95981276e8	1b0d338b-dcc6-469a-8a07-91fc866d650c	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Severe flash flood submerging road underpass' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.123294+05:30
9fc5e961-5ed2-4e92-9223-325e6b1f3d09	d3e8f880-62cd-4a76-b047-7d2e2541bea5	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Severe flash flood submerging road underpass' status has been updated to RESOLVED.	f	2026-10-28 23:44:00.16324+05:30
dfa16273-0561-4d25-a6c3-83898c4ce5aa	1b0d338b-dcc6-469a-8a07-91fc866d650c	80b77cd4-cb06-4ae4-aeeb-b44284a716bb	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Severe flash flood submerging road underpass' status has been updated to RESOLVED.	f	2026-10-28 23:44:00.164392+05:30
c33cea60-491e-4dc0-8d27-4b2c351d467d	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c29bf557-b71c-4c96-8dc5-6c509a91c550	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Vandalism and physical brawl in public alley' status has been updated to RESOLVED.	f	2026-10-28 23:44:00.202569+05:30
320c2b7d-0ac2-4856-9062-e91e9cefa8b0	d3e8f880-62cd-4a76-b047-7d2e2541bea5	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'Critical cardiac arrest at metro concourse'.	f	2026-10-28 23:44:00.243304+05:30
84eb6318-ec76-4eb7-bdee-d5699f563f8d	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'Critical cardiac arrest at metro concourse'.	f	2026-10-28 23:44:00.244464+05:30
85653961-2717-4aad-a0ab-9c88f0c863ae	d3e8f880-62cd-4a76-b047-7d2e2541bea5	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Critical cardiac arrest at metro concourse' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.282541+05:30
9e6c7d54-5d76-40cc-abd9-a3efd01a6291	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Critical cardiac arrest at metro concourse' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.283634+05:30
eca331e2-dceb-47fd-9b2d-925955ad4b85	d3e8f880-62cd-4a76-b047-7d2e2541bea5	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Critical cardiac arrest at metro concourse' status has been updated to RESOLVED.	f	2026-10-28 23:44:00.322747+05:30
59b3276f-d5c2-45a6-a110-f5b2a01b96eb	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	d5c850f7-dde6-43a4-8816-165473934c33	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Critical cardiac arrest at metro concourse' status has been updated to RESOLVED.	f	2026-10-28 23:44:00.324237+05:30
da1a51de-6d56-4659-b046-fdb4c8eaeafe	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'Head-on collision between SUV and auto-rickshaw'.	f	2026-10-28 23:44:00.366639+05:30
5b38b74d-3a94-48ca-aa0e-d17c1a609ce9	1b0d338b-dcc6-469a-8a07-91fc866d650c	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'Head-on collision between SUV and auto-rickshaw'.	f	2026-10-28 23:44:00.367729+05:30
36c61ee2-3bf7-4553-afce-f32c31ed480d	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Head-on collision between SUV and auto-rickshaw' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.406471+05:30
acbd17d3-c43a-4d5e-a8bb-387a6e158efe	1b0d338b-dcc6-469a-8a07-91fc866d650c	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Head-on collision between SUV and auto-rickshaw' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.407729+05:30
fbc4feeb-b230-4aca-8891-40c9d953a8a7	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Head-on collision between SUV and auto-rickshaw' status has been updated to RESOLVED.	f	2026-10-28 23:44:00.446248+05:30
cf3dd281-1549-414f-ab9c-ddc687866e96	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	fda156c2-ba30-4206-a4cd-25878f8d9b18	INCIDENT_CREATED	Incident Reported	Your incident report 'fire' has been registered.	f	2026-10-29 10:36:20.759467+05:30
4e32dbb4-13b2-44d6-bf46-c900642c16ba	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-28 23:44:00.524762+05:30
72d2bd84-5a5d-4dfc-97ba-f88cd5362eed	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-28 23:44:00.525823+05:30
7c470a8d-0969-471f-9f6a-56d41c2e4e01	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.563008+05:30
101b8d3e-62a1-4d05-81d4-be1086e7a943	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-28 23:44:00.56412+05:30
aeb365e1-2b84-4490-8061-447871499c33	d3e8f880-62cd-4a76-b047-7d2e2541bea5	c82046f2-86bc-4385-9f70-8c04a8f105fb	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	t	2026-10-28 23:44:00.483881+05:30
8644d7e5-8316-470f-87a8-c05c95339d1f	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	t	2026-10-28 23:44:00.61822+05:30
6d5dbb58-8d1c-4c8c-89f6-7befe416d718	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	0fcf5ecb-81d5-4cca-8321-e122a92f9b73	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to RESOLVED.	t	2026-10-28 23:44:00.619959+05:30
9437b789-2da8-4ac4-8a51-e629e564ad82	1b0d338b-dcc6-469a-8a07-91fc866d650c	c598a59a-3ac2-42aa-ac7f-66d4599cd927	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'Head-on collision between SUV and auto-rickshaw' status has been updated to RESOLVED.	t	2026-10-28 23:44:00.447435+05:30
7ce82845-03a4-4f68-9b8a-f419e13d17e8	d3e8f880-62cd-4a76-b047-7d2e2541bea5	5258b722-b474-4b8a-8e5d-beacb07c25a7	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 12:01:37.070002+05:30
d21eb11a-dd68-4794-8afc-5c4317401030	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	5258b722-b474-4b8a-8e5d-beacb07c25a7	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2236, 72.8779). Immediate response required.	f	2026-10-30 12:01:37.15577+05:30
964b58b2-0543-4918-99f6-8f4a1baf47a4	d3e8f880-62cd-4a76-b047-7d2e2541bea5	5258b722-b474-4b8a-8e5d-beacb07c25a7	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 12:01:47.203013+05:30
3108d63b-fac1-440b-8c53-e86f45589922	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	5258b722-b474-4b8a-8e5d-beacb07c25a7	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 12:01:47.216135+05:30
04f9057d-c0b1-47e9-82a9-3503421876ce	d3e8f880-62cd-4a76-b047-7d2e2541bea5	5258b722-b474-4b8a-8e5d-beacb07c25a7	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-30 12:02:05.951778+05:30
07f76672-2d9f-45b8-a9f5-8c307c00d5fa	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	5258b722-b474-4b8a-8e5d-beacb07c25a7	INCIDENT_STATUS_UPDATED	Incident Status Updated	Incident 'SOS Alert' status has been updated to IN_PROGRESS.	f	2026-10-30 12:02:05.958558+05:30
3d290549-8bf7-468b-9460-f939287f69ee	d3e8f880-62cd-4a76-b047-7d2e2541bea5	9f1712c9-c7e1-403e-b7a9-0822ed15886d	SOS_ALERT	SOS Alert Sent	Your SOS alert has been created. Emergency notifications are being dispatched.	f	2026-10-30 12:04:57.687751+05:30
44cce8ab-fd4e-483e-94d7-b47894035da0	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	9f1712c9-c7e1-403e-b7a9-0822ed15886d	SOS_ALERT	🚨 EMERGENCY: cit1 needs help!	cit1 has triggered an emergency SOS alert at (21.2235, 72.8778). Immediate response required.	f	2026-10-30 12:04:57.694589+05:30
3d0fc9f9-82b8-435b-a829-83f89ebcb133	d3e8f880-62cd-4a76-b047-7d2e2541bea5	9f1712c9-c7e1-403e-b7a9-0822ed15886d	INCIDENT_ASSIGNED	Volunteer Assigned	A volunteer responder has accepted your incident report 'SOS Alert'.	f	2026-10-30 12:05:06.127133+05:30
c2440d52-e67e-4cf2-ada5-19479cd58de2	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	9f1712c9-c7e1-403e-b7a9-0822ed15886d	INCIDENT_ASSIGNED	Incident Assignment Accepted	You have accepted the response assignment for incident 'SOS Alert'.	f	2026-10-30 12:05:06.1294+05:30
\.


--
-- Data for Name: sms_logs; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.sms_logs (id, incident_id, user_id, contact_id, recipient_phone_masked, provider, status, provider_message_id, error_type, error_message, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: user_credentials; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.user_credentials (id, user_id, hashed_password, created_at, updated_at) FROM stdin;
5d954db6-8f0a-47f5-8e56-9bf3ab980aa6	de093749-c93d-4a2a-8d35-5fdf5fec8629	$2b$12$RmaTiYCTa485aDbAnxCm..MYwLdkM8hYpo8KIdVMcqwqtlPkskqb6	2026-10-29 23:15:26.062686+05:30	2026-10-29 23:15:26.062689+05:30
1f901655-e63d-4084-86a6-aa16c66a8ebc	d3e8f880-62cd-4a76-b047-7d2e2541bea5	$2b$12$EaVn6U9VvYx2Xn1TqCp9werGj6MP0dfe/5ibJC9UMTjitJPyWEWGG	2026-10-28 23:43:55.82629+05:30	2026-10-28 23:43:55.826294+05:30
7f5f95a5-3888-42b6-85a3-395d603aa231	629a8c7b-5e1d-4b62-be57-f1fe9cf87492	$2b$12$oT9ps3FBwlOveaXWXa4NMeIYoAhujUx/GOfERym7zLwwbFkghfUtG	2026-10-28 23:43:56.125193+05:30	2026-10-28 23:43:56.125198+05:30
21912b12-d853-4757-8209-a25445cb87ac	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	$2b$12$3ZIM.09X5q2iyCHdx3ELaOqR.QyTgShh7wh/DQtpSQRULsaF1fayu	2026-10-28 23:43:56.42148+05:30	2026-10-28 23:43:56.421484+05:30
ab0a4194-1bf4-4d6c-bf14-29b0a4dd7404	1b0d338b-dcc6-469a-8a07-91fc866d650c	$2b$12$3Tdbc5bhlq5FwtF7l4m5heq0oI/hnsVO3FJz3Ne9EzCErUzDEvTJ6	2026-10-28 23:43:56.720838+05:30	2026-10-28 23:43:56.720842+05:30
507c6dbf-447c-4182-a9b2-e5c4770a31ab	3ac3e365-5247-46b6-ab3b-ec4894222ee1	$2b$12$cTIKRMqvr5AGLXy8PkKQ3.Bzc3EIlhv8wFDJwJZyr.LINlQDb9Yh2	2026-10-27 19:11:57.550685+05:30	2026-10-27 19:11:57.550689+05:30
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.users (id, full_name, phone_number, email, role, is_active, created_at, updated_at) FROM stdin;
de093749-c93d-4a2a-8d35-5fdf5fec8629	cit3	3434343434	cit3@gmail.com	CITIZEN	t	2026-10-29 23:15:25.724169+05:30	2026-10-29 23:15:25.724173+05:30
d3e8f880-62cd-4a76-b047-7d2e2541bea5	cit1	1212121212	cit1@gmail.com	CITIZEN	t	2026-10-28 23:43:55.557488+05:30	2026-10-28 23:43:55.557492+05:30
629a8c7b-5e1d-4b62-be57-f1fe9cf87492	cit2	2323232323	cit2@gmail.com	CITIZEN	t	2026-10-28 23:43:55.858465+05:30	2026-10-28 23:43:55.858469+05:30
aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	vol1	5656565656	vol1@gmail.com	VOLUNTEER	t	2026-10-28 23:43:56.154848+05:30	2026-10-28 23:43:56.154852+05:30
1b0d338b-dcc6-469a-8a07-91fc866d650c	vol2	6767676767	vol2@gmail.com	VOLUNTEER	f	2026-10-28 23:43:56.453527+05:30	2026-10-29 23:29:55.506589+05:30
3ac3e365-5247-46b6-ab3b-ec4894222ee1	System Commander	+919999900001	admin@swayam.org	ADMIN	t	2026-10-27 19:11:57.168822+05:30	2026-10-27 19:11:57.168826+05:30
\.


--
-- Data for Name: volunteers; Type: TABLE DATA; Schema: public; Owner: swayam_user
--

COPY public.volunteers (id, user_id, is_available, current_latitude, current_longitude, created_at, updated_at) FROM stdin;
0064a649-44a9-4d41-ab90-308a50e0453d	1b0d338b-dcc6-469a-8a07-91fc866d650c	t	12.9850000	77.6100000	2026-10-28 23:43:56.72217+05:30	2026-10-30 11:57:57.988018+05:30
53905c21-119a-4026-888d-bbda87dbb352	aba6a6ae-9932-4e7e-aa1b-7240348a0dcf	t	21.2235344	72.8778019	2026-10-28 23:43:56.423569+05:30	2026-10-30 12:34:09.757128+05:30
\.


--
-- Name: admin_audit_logs admin_audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.admin_audit_logs
    ADD CONSTRAINT admin_audit_logs_pkey PRIMARY KEY (id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: device_tokens device_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.device_tokens
    ADD CONSTRAINT device_tokens_pkey PRIMARY KEY (id);


--
-- Name: emergency_contacts emergency_contacts_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.emergency_contacts
    ADD CONSTRAINT emergency_contacts_pkey PRIMARY KEY (id);


--
-- Name: incident_assignments incident_assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incident_assignments
    ADD CONSTRAINT incident_assignments_pkey PRIMARY KEY (id);


--
-- Name: incident_media incident_media_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incident_media
    ADD CONSTRAINT incident_media_pkey PRIMARY KEY (id);


--
-- Name: incidents incidents_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incidents
    ADD CONSTRAINT incidents_pkey PRIMARY KEY (id);


--
-- Name: notifications notifications_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_pkey PRIMARY KEY (id);


--
-- Name: sms_logs sms_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.sms_logs
    ADD CONSTRAINT sms_logs_pkey PRIMARY KEY (id);


--
-- Name: user_credentials user_credentials_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.user_credentials
    ADD CONSTRAINT user_credentials_pkey PRIMARY KEY (id);


--
-- Name: user_credentials user_credentials_user_id_key; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.user_credentials
    ADD CONSTRAINT user_credentials_user_id_key UNIQUE (user_id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_phone_number_key; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_phone_number_key UNIQUE (phone_number);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: volunteers volunteers_pkey; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.volunteers
    ADD CONSTRAINT volunteers_pkey PRIMARY KEY (id);


--
-- Name: volunteers volunteers_user_id_key; Type: CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.volunteers
    ADD CONSTRAINT volunteers_user_id_key UNIQUE (user_id);


--
-- Name: ix_admin_audit_logs_action; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_admin_audit_logs_action ON public.admin_audit_logs USING btree (action);


--
-- Name: ix_admin_audit_logs_admin_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_admin_audit_logs_admin_id ON public.admin_audit_logs USING btree (admin_id);


--
-- Name: ix_admin_audit_logs_created_at; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_admin_audit_logs_created_at ON public.admin_audit_logs USING btree (created_at);


--
-- Name: ix_admin_audit_logs_target_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_admin_audit_logs_target_id ON public.admin_audit_logs USING btree (target_id);


--
-- Name: ix_admin_audit_logs_target_type; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_admin_audit_logs_target_type ON public.admin_audit_logs USING btree (target_type);


--
-- Name: ix_device_tokens_token; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE UNIQUE INDEX ix_device_tokens_token ON public.device_tokens USING btree (token);


--
-- Name: ix_device_tokens_user_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_device_tokens_user_id ON public.device_tokens USING btree (user_id);


--
-- Name: ix_emergency_contacts_user_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_emergency_contacts_user_id ON public.emergency_contacts USING btree (user_id);


--
-- Name: ix_incident_assignments_incident_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incident_assignments_incident_id ON public.incident_assignments USING btree (incident_id);


--
-- Name: ix_incident_assignments_status; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incident_assignments_status ON public.incident_assignments USING btree (status);


--
-- Name: ix_incident_assignments_volunteer_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incident_assignments_volunteer_id ON public.incident_assignments USING btree (volunteer_id);


--
-- Name: ix_incident_media_incident_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incident_media_incident_id ON public.incident_media USING btree (incident_id);


--
-- Name: ix_incident_media_uploader_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incident_media_uploader_id ON public.incident_media USING btree (uploader_id);


--
-- Name: ix_incidents_ai_suggested_severity; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_ai_suggested_severity ON public.incidents USING btree (ai_suggested_severity);


--
-- Name: ix_incidents_created_at; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_created_at ON public.incidents USING btree (created_at);


--
-- Name: ix_incidents_incident_type; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_incident_type ON public.incidents USING btree (incident_type);


--
-- Name: ix_incidents_operational_priority; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_operational_priority ON public.incidents USING btree (operational_priority);


--
-- Name: ix_incidents_reporter_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_reporter_id ON public.incidents USING btree (reporter_id);


--
-- Name: ix_incidents_severity; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_severity ON public.incidents USING btree (severity);


--
-- Name: ix_incidents_status; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_incidents_status ON public.incidents USING btree (status);


--
-- Name: ix_notifications_incident_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_notifications_incident_id ON public.notifications USING btree (incident_id);


--
-- Name: ix_notifications_is_read; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_notifications_is_read ON public.notifications USING btree (is_read);


--
-- Name: ix_notifications_user_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_notifications_user_id ON public.notifications USING btree (user_id);


--
-- Name: ix_sms_logs_contact_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_sms_logs_contact_id ON public.sms_logs USING btree (contact_id);


--
-- Name: ix_sms_logs_incident_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_sms_logs_incident_id ON public.sms_logs USING btree (incident_id);


--
-- Name: ix_sms_logs_status; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_sms_logs_status ON public.sms_logs USING btree (status);


--
-- Name: ix_sms_logs_user_id; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_sms_logs_user_id ON public.sms_logs USING btree (user_id);


--
-- Name: ix_users_role; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_users_role ON public.users USING btree (role);


--
-- Name: ix_volunteers_is_available; Type: INDEX; Schema: public; Owner: swayam_user
--

CREATE INDEX ix_volunteers_is_available ON public.volunteers USING btree (is_available);


--
-- Name: admin_audit_logs admin_audit_logs_admin_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.admin_audit_logs
    ADD CONSTRAINT admin_audit_logs_admin_id_fkey FOREIGN KEY (admin_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: device_tokens device_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.device_tokens
    ADD CONSTRAINT device_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: emergency_contacts emergency_contacts_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.emergency_contacts
    ADD CONSTRAINT emergency_contacts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: incident_assignments incident_assignments_incident_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incident_assignments
    ADD CONSTRAINT incident_assignments_incident_id_fkey FOREIGN KEY (incident_id) REFERENCES public.incidents(id) ON DELETE CASCADE;


--
-- Name: incident_assignments incident_assignments_volunteer_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incident_assignments
    ADD CONSTRAINT incident_assignments_volunteer_id_fkey FOREIGN KEY (volunteer_id) REFERENCES public.volunteers(id) ON DELETE RESTRICT;


--
-- Name: incident_media incident_media_incident_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incident_media
    ADD CONSTRAINT incident_media_incident_id_fkey FOREIGN KEY (incident_id) REFERENCES public.incidents(id) ON DELETE CASCADE;


--
-- Name: incident_media incident_media_uploader_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incident_media
    ADD CONSTRAINT incident_media_uploader_id_fkey FOREIGN KEY (uploader_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: incidents incidents_reporter_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.incidents
    ADD CONSTRAINT incidents_reporter_id_fkey FOREIGN KEY (reporter_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: notifications notifications_incident_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_incident_id_fkey FOREIGN KEY (incident_id) REFERENCES public.incidents(id) ON DELETE SET NULL;


--
-- Name: notifications notifications_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.notifications
    ADD CONSTRAINT notifications_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: sms_logs sms_logs_contact_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.sms_logs
    ADD CONSTRAINT sms_logs_contact_id_fkey FOREIGN KEY (contact_id) REFERENCES public.emergency_contacts(id) ON DELETE SET NULL;


--
-- Name: sms_logs sms_logs_incident_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.sms_logs
    ADD CONSTRAINT sms_logs_incident_id_fkey FOREIGN KEY (incident_id) REFERENCES public.incidents(id) ON DELETE SET NULL;


--
-- Name: sms_logs sms_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.sms_logs
    ADD CONSTRAINT sms_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;


--
-- Name: user_credentials user_credentials_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.user_credentials
    ADD CONSTRAINT user_credentials_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: volunteers volunteers_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: swayam_user
--

ALTER TABLE ONLY public.volunteers
    ADD CONSTRAINT volunteers_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict M29STk84n383pKHZkoXeTcKF9WthHGoc7CeB7e2WF0cSM62hV5bq7J9L3pCfcAc

