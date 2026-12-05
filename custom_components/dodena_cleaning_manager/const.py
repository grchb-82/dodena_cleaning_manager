DOMAIN = 'dodena_cleaning_manager'
NAME = 'DODENA Cleaning Manager'
PLATFORMS = ['sensor', 'binary_sensor', 'number', 'button', 'switch']
DEFAULT_ROOMS = {k: {'name': v, 'vacuum': '', 'segment': 0} for k, v in [
    ('kuche', 'Küche'), ('wohnzimmer', 'Wohnzimmer'), ('esszimmer', 'Esszimmer'),
    ('club', 'Club'), ('bad', 'Bad'), ('gasteklo', 'Gästeklo'), ('foyer_1og', 'Foyer 1. OG'),
    ('schlafzimmer_mutter', 'Schlafzimmer Mutter'), ('vorraum_mutter', 'Vorraum Mutter')]}
