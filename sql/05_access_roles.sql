CREATE ROLE IF NOT EXISTS 'rzd_observer_role',
    'rzd_registrar_role', 'rzd_data_admin_role';

GRANT SELECT ON rzd_training.* TO 'rzd_observer_role';
GRANT EXECUTE ON PROCEDURE rzd_training.get_shift_briefing_status
    TO 'rzd_observer_role';

GRANT 'rzd_observer_role' TO 'rzd_registrar_role';
GRANT INSERT ON rzd_training.event_results TO 'rzd_registrar_role';
GRANT UPDATE (result, document_number, recorded_at, notes)
    ON rzd_training.event_results TO 'rzd_registrar_role';

GRANT 'rzd_observer_role' TO 'rzd_data_admin_role';
GRANT INSERT, UPDATE, DELETE ON rzd_training.*
    TO 'rzd_data_admin_role';
