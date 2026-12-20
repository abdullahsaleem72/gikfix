"""
GIKFix AI Module - Benchmark Dataset
Contains 210 realistic, labelled campus maintenance complaints from GIKI
across four core departments: IT, Electrical, Plumbing, Hostel.
Used to train and evaluate the Automated NLP Issue Routing Engine.
"""

LABELED_COMPLAINTS = [
    # ==================== IT DEPARTMENT (55 items) ====================
    {"text": "Wi-Fi in Hostel 8 Room 214 keeps disconnecting every few minutes and says no internet access", "dept": "IT"},
    {"text": "Eduroam login is failing on my laptop in the central library reading hall", "dept": "IT"},
    {"text": "Computer PC-14 in CS Lab 2 has a blue screen of death crash on Windows boot", "dept": "IT"},
    {"text": "The overhead multimedia projector in Lecture Hall 1 has a yellow tint and no HDMI signal", "dept": "IT"},
    {"text": "Ethernet LAN port on the wall in Room 102 Hostel 1 is damaged and no cable clicks in", "dept": "IT"},
    {"text": "Cannot access the student portal from hostel network due to DNS server failure", "dept": "IT"},
    {"text": "Smart interactive whiteboard in Mechanical building seminar room is unresponsive to touch", "dept": "IT"},
    {"text": "Network switch on the second floor of Hostel 11 is blinking red and entire wing has no internet", "dept": "IT"},
    {"text": "Lab printer in Electrical Dept Computer Lab has a paper jam and error code 50.4", "dept": "IT"},
    {"text": "Wi-Fi signal strength is extremely weak inside room 305 of hostel 4", "dept": "IT"},
    {"text": "Monitor flickering constantly on workstation 7 in Software Engineering lab", "dept": "IT"},
    {"text": "Cannot print lab assignments from the communal printer in the library computer section", "dept": "IT"},
    {"text": "Cisco wireless access point in FME hallway has fallen off its bracket and dangling by wire", "dept": "IT"},
    {"text": "IP address conflict message appearing when connecting to GIKI-Student Wi-Fi network", "dept": "IT"},
    {"text": "Keyboard and optical mouse not recognized by desktop terminal 3 in CAD/CAM lab", "dept": "IT"},
    {"text": "Fiber optic link between admin block and academic block experiencing heavy packet loss", "dept": "IT"},
    {"text": "Student email login credentials locked out after password reset request", "dept": "IT"},
    {"text": "VGA cable connector pins are bent in Classroom C-3 multimedia console", "dept": "IT"},
    {"text": "Network jack plate pulled out of wall exposing ethernet RJ45 wires in lab 1", "dept": "IT"},
    {"text": "Software compiler license server unreachable from Faculty of Computer Science labs", "dept": "IT"},
    {"text": "Wireless internet completely dead in Hostel 9 ground floor corridor", "dept": "IT"},
    {"text": "Audio system speakers buzzing loudly whenever projector is powered on in Auditorium", "dept": "IT"},
    {"text": "Desktop CPU in room 12 of faculty offices will not turn on, power button stuck", "dept": "IT"},
    {"text": "GIKI Portal displays database timeout error 504 when attempting course registration", "dept": "IT"},
    {"text": "Internet speed has dropped below 100 kbps across all rooms in Hostel 12 wing B", "dept": "IT"},
    {"text": "Microphone in Lecture Hall 2 podium has severe static noise during professor lecture", "dept": "IT"},
    {"text": "HDMI switch box broken in classroom A-1, cannot switch between laptop and PC", "dept": "IT"},
    {"text": "Library RFID book check-out terminal is frozen on scanning screen", "dept": "IT"},
    {"text": "Hostel Wi-Fi captive portal authentication page does not load on mobile devices", "dept": "IT"},
    {"text": "LAN cable in server rack 3 is frayed and causing intermittent connectivity drops", "dept": "IT"},
    {"text": "High ping latency and jitter making online quiz submissions impossible in Hostel 7", "dept": "IT"},
    {"text": "Projector remote control missing from Classroom B-4 multimedia podium", "dept": "IT"},
    {"text": "Webcam and conference speakerphone not working in VC video conference room", "dept": "IT"},
    {"text": "Computer lab 3 airplay receiver not connecting with instructor iPad", "dept": "IT"},
    {"text": "Firewall blocking access to GitHub repositories on academic network", "dept": "IT"},
    {"text": "Access point reboot required in Hostel 2 third floor, SSID disappeared", "dept": "IT"},
    {"text": "Network printer in Dean office showing out of memory error on PDF jobs", "dept": "IT"},
    {"text": "Computer workstation hard drive making clicking noises and failing to load OS", "dept": "IT"},
    {"text": "Display port adapter broken in Metallurgy department meeting room", "dept": "IT"},
    {"text": "Hostel 3 Wi-Fi router keeps resetting to factory defaults every hour", "dept": "IT"},
    {"text": "Digital signage screen at the campus entrance is displaying black screen", "dept": "IT"},
    {"text": "Need network cable crimped and connected for new lab workstation", "dept": "IT"},
    {"text": "Cannot ping default gateway from lab machines in AI research center", "dept": "IT"},
    {"text": "Lecture recording camera is out of focus and cannot be controlled via pan-tilt", "dept": "IT"},
    {"text": "Student VPN server is rejecting SSL certificates during remote access", "dept": "IT"},
    {"text": "Classroom ceiling projector bulb burnt out, lamp warning indicator blinking red", "dept": "IT"},
    {"text": "Hostel 10 Wi-Fi speed test shows 0.1 Mbps download and high packet drop", "dept": "IT"},
    {"text": "Network wall port dead in faculty apartment F-12 study room", "dept": "IT"},
    {"text": "Computer monitor screen has green vertical lines running down the center", "dept": "IT"},
    {"text": "Sound mixer in GIKI convention center has one dead channel", "dept": "IT"},
    {"text": "Wireless coverage zero in corner rooms 315-320 of Hostel 6", "dept": "IT"},
    {"text": "Network switch fan in telecom closet making extremely loud screeching noise", "dept": "IT"},
    {"text": "Classroom wireless presenter clicker not pairing with presentation computer", "dept": "IT"},
    {"text": "Ethernet patch cord chewed by rodents in ceiling conduit near lab 4", "dept": "IT"},
    {"text": "Computer terminal in cyber library has sticky keys on the keyboard", "dept": "IT"},

    # ==================== ELECTRICAL DEPARTMENT (53 items) ====================
    {"text": "Electric wall socket sparking when plugging in laptop charger in Hostel 8 Room 112", "dept": "Electrical"},
    {"text": "Main circuit breaker tripped in wing C of Hostel 5, complete blackout in 8 rooms", "dept": "Electrical"},
    {"text": "Ceiling fan making loud grinding noise and running at dangerously low speed in Room 204", "dept": "Electrical"},
    {"text": "Tube light in Hostel 1 corridor is blinking erratically and causing severe eye strain", "dept": "Electrical"},
    {"text": "Burning plastic smell coming from the electrical switchboard near classroom 201", "dept": "Electrical"},
    {"text": "Power outlet has no current in Room 410 Hostel 7, phone and laptop cannot charge", "dept": "Electrical"},
    {"text": "Exhaust fan in shared washroom ground floor Hostel 3 has stopped spinning", "dept": "Electrical"},
    {"text": "Street light outside Hostel 10 path is completely dark creating security hazard at night", "dept": "Electrical"},
    {"text": "Voltage fluctuations in Hostel 11 causing study lamps and laptop adapters to heat up", "dept": "Electrical"},
    {"text": "Ceiling fan regulator broken and knob spinning loose, fan stuck on maximum speed", "dept": "Electrical"},
    {"text": "Light switch in bathroom broken and stuck in off position in faculty flat B-3", "dept": "Electrical"},
    {"text": "Exposed copper wire dangling from open junction box in the physics lab corridor", "dept": "Electrical"},
    {"text": "Air conditioner in computer lab 1 is blowing warm air and compressor not turning on", "dept": "Electrical"},
    {"text": "UPS battery backup in server room emitting loud continuous beeping tone", "dept": "Electrical"},
    {"text": "Main distribution board breaker tripping repeatedly whenever electric kettle is plugged in", "dept": "Electrical"},
    {"text": "LED panel light in library discussion room 2 is burnt out and needs replacement", "dept": "Electrical"},
    {"text": "Electric shock felt when touching the metal body of the water cooler near mess hall", "dept": "Electrical"},
    {"text": "Three phase power outage in metallurgy workshop, heavy machinery stopped", "dept": "Electrical"},
    {"text": "Ceiling fan shaking violently on its mount in Room 109 Hostel 6, danger of falling", "dept": "Electrical"},
    {"text": "Extension board installed in lab has scorched burn marks around socket 3", "dept": "Electrical"},
    {"text": "Emergency exit sign illumination light is unlit on the 2nd floor staircase", "dept": "Electrical"},
    {"text": "Floodlight in the campus sports complex court 2 is not illuminating", "dept": "Electrical"},
    {"text": "Wall socket faceplate cracked and loose in Hostel 4 room 218", "dept": "Electrical"},
    {"text": "Inverter power not switching over during campus load shedding in faculty lodge", "dept": "Electrical"},
    {"text": "Electrical wiring in corridor ceiling tray has sparked and left black soot marks", "dept": "Electrical"},
    {"text": "Chandelier light bulbs burnt out in GIKI guest house dining room", "dept": "Electrical"},
    {"text": "Fan capacitor needs replacement in Room 301 Hostel 2, fan barely rotating", "dept": "Electrical"},
    {"text": "Outdoor security spotlight near hostel perimeter fence is dead", "dept": "Electrical"},
    {"text": "Electric heater socket has melted slightly from overcurrent in warden office", "dept": "Electrical"},
    {"text": "Corridor light sensor not turning on lights after dark in civil engineering wing", "dept": "Electrical"},
    {"text": "Substation transformer humming unusually loud near academic block gate", "dept": "Electrical"},
    {"text": "No electricity in entire 3rd floor wing of Hostel 12 after thunderstorm", "dept": "Electrical"},
    {"text": "Light switch panel loose and coming out of gypsum wall in seminar hall", "dept": "Electrical"},
    {"text": "Electric bell in lecture complex is not ringing between class periods", "dept": "Electrical"},
    {"text": "Motor starter panel for water pump in hostel 9 is not powering on", "dept": "Electrical"},
    {"text": "Ground fault circuit interrupter tripping in chemistry wet lab", "dept": "Electrical"},
    {"text": "Wall sconce light fixture hanging by wire in administration reception", "dept": "Electrical"},
    {"text": "Frequent power blinks damaging delicate laboratory measurement equipment", "dept": "Electrical"},
    {"text": "Electric insect killer machine in mess dining hall is not working", "dept": "Electrical"},
    {"text": "Air curtain unit above main library entrance not blowing air", "dept": "Electrical"},
    {"text": "Electrical conduit pipe cracked open near outdoor walkway", "dept": "Electrical"},
    {"text": "Ceiling fan speed controller makes buzzing sound when dimmed", "dept": "Electrical"},
    {"text": "Power socket sparks every time three pin plug is inserted in lab 3", "dept": "Electrical"},
    {"text": "Main lighting panel MCB lever will not stay in UP position in hostel basement", "dept": "Electrical"},
    {"text": "Street lamp pole near faculty club has bare electrical wire at base", "dept": "Electrical"},
    {"text": "Desk lamp outlet on library carrels has zero voltage reading", "dept": "Electrical"},
    {"text": "Exhaust fan motor overheated and stopped working in mess kitchen", "dept": "Electrical"},
    {"text": "Generator changeover switch failed to transfer power during outage", "dept": "Electrical"},
    {"text": "Electric hand dryer in central academic block restroom not turning on", "dept": "Electrical"},
    {"text": "Halogen bulb shattered inside stage spotlight in auditorium", "dept": "Electrical"},
    {"text": "Socket pins broken inside wall receptacle in Room 105 Hostel 8", "dept": "Electrical"},
    {"text": "Short circuit tripped the entire phase in student center cafeteria", "dept": "Electrical"},
    {"text": "Frayed power cable on water dispenser posing electrocution risk", "dept": "Electrical"},

    # ==================== PLUMBING DEPARTMENT (52 items) ====================
    {"text": "Severe water pipe leak in Hostel 8 ground floor corridor, ceiling dripping water", "dept": "Plumbing"},
    {"text": "Flush tank in washroom 3rd floor Hostel 1 is continuously overflowing and wasting water", "dept": "Plumbing"},
    {"text": "No hot water coming from the geyser in Hostel 4 wing A bathrooms this morning", "dept": "Plumbing"},
    {"text": "Wash basin sink drain completely clogged with standing dirty water in Hostel 7 Room 104", "dept": "Plumbing"},
    {"text": "Water tap in bathroom is dripping constantly and cannot be shut tightly", "dept": "Plumbing"},
    {"text": "Main overhead water supply tank in Hostel 11 is empty, zero water pressure in taps", "dept": "Plumbing"},
    {"text": "Sewage pipe blocked and foul smelling water backing up in ground floor washrooms", "dept": "Plumbing"},
    {"text": "Shower head in Hostel 2 room bathroom is spraying water sideways due to mineral clogging", "dept": "Plumbing"},
    {"text": "PVC pipe joint burst behind the mess hall, clean water gushing onto the lawn", "dept": "Plumbing"},
    {"text": "Toilet bowl leaking water from the base onto the floor tiles in Room 202 Hostel 9", "dept": "Plumbing"},
    {"text": "Water filter dispenser in academic block corridor dispensing dirty brownish water", "dept": "Plumbing"},
    {"text": "Geyser pilot light extinguished and gas smell detected near boiler room in Hostel 3", "dept": "Plumbing"},
    {"text": "Urinal flush valve stuck open and flushing continuously in central library restroom", "dept": "Plumbing"},
    {"text": "Low water pressure on third floor washrooms, impossible to take shower", "dept": "Plumbing"},
    {"text": "Sink drain pipe under the basin is cracked and leaking water onto the cabinet floor", "dept": "Plumbing"},
    {"text": "Water heater thermostat failed, water is scalding dangerously hot in Hostel 6", "dept": "Plumbing"},
    {"text": "Floor drain trap in hostel bathroom blocked with hair and soap scum, water pooling", "dept": "Plumbing"},
    {"text": "Muslim shower hose pipe torn and spraying water whenever main valve opened", "dept": "Plumbing"},
    {"text": "Drinking water cooler compressor running but water is warm and tap is broken", "dept": "Plumbing"},
    {"text": "External drainage gutter overflowing onto the pedestrian pathway after rain", "dept": "Plumbing"},
    {"text": "Water tap handle snapped off in faculty residence kitchen, cannot turn off water", "dept": "Plumbing"},
    {"text": "Sewer manhole cover displaced and emitting hazardous stench near Hostel 5", "dept": "Plumbing"},
    {"text": "Hot water line has zero pressure while cold water line is running normal in Hostel 10", "dept": "Plumbing"},
    {"text": "Kitchen grease trap in student mess is clogged and overflowing into pantry", "dept": "Plumbing"},
    {"text": "Water pump in hostel 12 pump room making high pitched squeal and not pumping", "dept": "Plumbing"},
    {"text": "Washroom mirror basin tap loose and rotating 360 degrees when turned", "dept": "Plumbing"},
    {"text": "Clogged toilet commode in hostel 8 common washroom needs plunger clearing", "dept": "Plumbing"},
    {"text": "Underground water pipe leaking under asphalt road near medical center", "dept": "Plumbing"},
    {"text": "Water storage tank ball float valve broken causing continuous overflow from rooftop", "dept": "Plumbing"},
    {"text": "Rusty water coming out of taps in Hostel 1 wing B since yesterday", "dept": "Plumbing"},
    {"text": "Washroom ceiling plaster collapsing due to chronic water seepage from floor above", "dept": "Plumbing"},
    {"text": "Drain pipe disconnected under chemistry laboratory sink, chemical waste leaking", "dept": "Plumbing"},
    {"text": "Shower mixer valve leaking inside wall cavity in faculty flat C-8", "dept": "Plumbing"},
    {"text": "Hand wash sink faucet aerator completely blocked with lime scale in FME building", "dept": "Plumbing"},
    {"text": "Water pressure pump not turning on automatically in academic complex", "dept": "Plumbing"},
    {"text": "Outdoor sprinkler system broken and spraying water directly onto electrical pole", "dept": "Plumbing"},
    {"text": "Commode flush handle disconnected from flapper chain inside water tank", "dept": "Plumbing"},
    {"text": "Sump pump in building basement failed during heavy rain causing floor flooding", "dept": "Plumbing"},
    {"text": "Bathtub drainage stopper stuck closed in executive guest suite", "dept": "Plumbing"},
    {"text": "Water line valve jammed and cannot be turned off for maintenance in Hostel 2", "dept": "Plumbing"},
    {"text": "Hostel 7 geyser burner producing black soot, needs gas jet cleaning", "dept": "Plumbing"},
    {"text": "Main water meter leaking at coupling joint near main campus gate", "dept": "Plumbing"},
    {"text": "Foul gas smell coming up through the shower floor drain in room 312 Hostel 4", "dept": "Plumbing"},
    {"text": "Flexible braided connector pipe to wash basin burst under high pressure", "dept": "Plumbing"},
    {"text": "Mess kitchen dishwashing sink drainage backing up with grease and food waste", "dept": "Plumbing"},
    {"text": "Water tap spindle worn out, water spraying out from around the spindle head", "dept": "Plumbing"},
    {"text": "Hostel rooftop rain water downspout pipe disconnected and flooding balcony", "dept": "Plumbing"},
    {"text": "No water in washrooms throughout Hostel 9 second floor for the past 6 hours", "dept": "Plumbing"},
    {"text": "Toilet flush siphon pipe cracked and leaking clean water into bowl constantly", "dept": "Plumbing"},
    {"text": "Water cooler filtration cartridge overdue for replacement, taste is unpleasant", "dept": "Plumbing"},
    {"text": "Washroom gully trap blocked causing wastewater to back up into shower cubicle", "dept": "Plumbing"},
    {"text": "Pipe union fitting dripping water directly onto student bed in room 108", "dept": "Plumbing"},

    # ==================== HOSTEL ADMIN (50 items) ====================
    {"text": "Wooden bed plank broken in Hostel 8 Room 214, mattress sagging through the middle", "dept": "Hostel"},
    {"text": "Cupboard wardrobe lock is jammed and student cannot retrieve clothes or textbooks", "dept": "Hostel"},
    {"text": "Room door handle broken off, difficult to close or latch door from outside", "dept": "Hostel"},
    {"text": "Window mosquito wire mesh screen is torn allowing insects and mosquitoes inside room", "dept": "Hostel"},
    {"text": "Study table drawer runner track broken and drawer fell off onto floor in Room 105", "dept": "Hostel"},
    {"text": "Hostel room key lost, student needs duplicate key issued or lock replacement by caretaker", "dept": "Hostel"},
    {"text": "Study chair wheel caster broken off, chair unstable and dangerous to sit on", "dept": "Hostel"},
    {"text": "Severe wall dampness and peeling paint in Room 302 Hostel 1, mould forming on wall", "dept": "Hostel"},
    {"text": "Curtain rod bracket pulled out of masonry wall above hostel bedroom window", "dept": "Hostel"},
    {"text": "Mattress provided is severely stained and worn out, requesting replacement from warden store", "dept": "Hostel"},
    {"text": "Hostel room door latch lock cylinder is misaligned and key gets stuck inside", "dept": "Hostel"},
    {"text": "Termites found infesting the wooden cupboard in Hostel 3 ground floor room 12", "dept": "Hostel"},
    {"text": "Window glass pane cracked and rattling dangerously in strong wind in Room 411", "dept": "Hostel"},
    {"text": "Bed side wooden railing loose and wobbling in Hostel 6 room 209", "dept": "Hostel"},
    {"text": "Notice board in hostel TV lounge broken and glass cover shattered", "dept": "Hostel"},
    {"text": "Hostel room door scraping heavily against the tile floor, difficult to push open", "dept": "Hostel"},
    {"text": "Pest control needed in Hostel 7 wing B due to cockroach infestation in corridor cupboards", "dept": "Hostel"},
    {"text": "Study desk laminate veneer is peeling off with sharp edges snagging clothing", "dept": "Hostel"},
    {"text": "Book shelf screws pulled loose from wall above bed posing hazard of falling", "dept": "Hostel"},
    {"text": "Hostel common room table tennis paddle and net broken, needs sports caretaker", "dept": "Hostel"},
    {"text": "Room ceiling has water marks and peeling plaster from upper floor leakage", "dept": "Hostel"},
    {"text": "Hostel corridor window latch broken, window bangs loudly throughout the night", "dept": "Hostel"},
    {"text": "Wardrobe door hinge screws stripped and door hanging crookedly", "dept": "Hostel"},
    {"text": "Laundry room drying rack broken in Hostel 11 basement", "dept": "Hostel"},
    {"text": "Dustbin missing from shared washroom lobby in Hostel 4 first floor", "dept": "Hostel"},
    {"text": "Hostel entrance heavy glass door hydraulic door closer slamming shut with force", "dept": "Hostel"},
    {"text": "Room allocation inventory list discrepancy, missing one study chair upon check-in", "dept": "Hostel"},
    {"text": "Shoe rack in hostel foyer broken and collapsed under weight of shoes", "dept": "Hostel"},
    {"text": "Hostel room balcony door bolt rusted and seized shut in Room 304 Hostel 10", "dept": "Hostel"},
    {"text": "Stray cat entered hostel wing through broken basement ventilation louvers", "dept": "Hostel"},
    {"text": "Caretaker not available during posted duty hours to sign hostel clearance slip", "dept": "Hostel"},
    {"text": "Hostel TV lounge sofa foam torn and springs poking through upholstery", "dept": "Hostel"},
    {"text": "Excessive noise from adjacent hostel wing after quiet hours curfew, warden intervention needed", "dept": "Hostel"},
    {"text": "Room door key number does not match padlock given by warden office", "dept": "Hostel"},
    {"text": "Hostel water cooler area has broken floor tiles causing tripping hazard", "dept": "Hostel"},
    {"text": "Ironing table board padding completely scorched in common ironing room", "dept": "Hostel"},
    {"text": "Hostel prayer room carpet needs deep cleaning and vacuuming", "dept": "Hostel"},
    {"text": "Window blind cord snapped, window shade permanently stuck in half-open state", "dept": "Hostel"},
    {"text": "Hostel gym exercise machine cable snapped in recreation center", "dept": "Hostel"},
    {"text": "Bed frame metal joint squeaking loudly with every movement in Room 115", "dept": "Hostel"},
    {"text": "Door peep hole viewer is scratched and opaque in faculty hostel unit", "dept": "Hostel"},
    {"text": "Luggage storage room door padlock rusted and cannot be opened with master key", "dept": "Hostel"},
    {"text": "Bathroom door wooden bottom swollen from moisture and will not close into frame", "dept": "Hostel"},
    {"text": "Hostel study hall chairs need rubber feet pads to stop screeching on tiled floor", "dept": "Hostel"},
    {"text": "Wall clock in hostel mess hall stopped working, needs new battery", "dept": "Hostel"},
    {"text": "Hostel garden bench outside hostel 12 has broken wooden slats", "dept": "Hostel"},
    {"text": "Ceiling corner in room 208 has cobwebs and needs janitorial deep clean", "dept": "Hostel"},
    {"text": "Hostel caretaker office window grill loose and needs welding repair", "dept": "Hostel"},
    {"text": "Room wall peg coat hooks pulled out of concrete wall in Room 217", "dept": "Hostel"},
    {"text": "Hostel badminton court net torn and boundary lines faded", "dept": "Hostel"}
]


def get_dataset():
    """Returns the full benchmark dataset of 210 labelled complaints."""
    return LABELED_COMPLAINTS


def get_train_test_split(test_ratio=0.25, random_seed=42):
    """
    Splits the 210 complaints into training and test sets
    with stratified representation across all 4 departments.
    """
    import random
    rnd = random.Random(random_seed)

    by_dept = {}
    for item in LABELED_COMPLAINTS:
        by_dept.setdefault(item["dept"], []).append(item)

    train_data = []
    test_data = []

    for dept, items in by_dept.items():
        shuffled = list(items)
        rnd.shuffle(shuffled)
        split_idx = int(len(shuffled) * (1 - test_ratio))
        train_data.extend(shuffled[:split_idx])
        test_data.extend(shuffled[split_idx:])

    rnd.shuffle(train_data)
    rnd.shuffle(test_data)
    return train_data, test_data


if __name__ == "__main__":
    train, test = get_train_test_split()
    print(f"Total complaints: {len(LABELED_COMPLAINTS)}")
    print(f"Train split: {len(train)} items")
    print(f"Test split: {len(test)} items")
    depts = set(x['dept'] for x in LABELED_COMPLAINTS)
    for d in sorted(depts):
        cnt = sum(1 for x in LABELED_COMPLAINTS if x['dept'] == d)
        print(f" - {d}: {cnt} items")
