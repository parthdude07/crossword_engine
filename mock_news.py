"""Eight fictional local newspaper editions. Brackets are editorial noun annotations."""
from datetime import timedelta
import re

EDITIONS = """
sports|Harbour [relay] squad sets a school record|The anchor ran the last leg with a borrowed [baton].
sports|Rovers secure the [shield] in extra time|The winning header came from a short [corner].
entertainment|Midnight [opera] moves into the old station|The stage crew built a [clock] from recovered signs.
entertainment|Youth [choir] opens the winter festival|The closing song featured a single [violin].
current_affairs|Council approves a night [ferry] for commuters|The pilot service will use the eastern [pier].
current_affairs|Repair shops test a shared [tablet] for bookings|Each shop scans a [token] when a job is complete.
other|Museum restores a missing [shell] collection|A handwritten [atlas] helped identify the specimens.
other|Garden opens a heated [pond] to visitors|Volunteers planted a ring of [reeds] along the bank.

sports|Valley [rider] wins the hill climb|Officials moved the finish to a stone [arch].
sports|Seaside club launches a girls' [rugby] league|The first fixture will use the school [oval].
entertainment|Festival [film] traces the town's lost canal|Its director recorded the soundtrack on [tape].
entertainment|Puppet [theatre] returns to the market|The lead puppet wears a coat of green [silk].
current_affairs|Assembly votes to extend the bus [pass]|The subsidy draws on the parking [levy].
current_affairs|Foundry unveils a lighter [motor] for cargo bikes|The casing uses recycled [alloy].
other|Rescuers release a young [otter] upriver|A floating [crate] carried the animal to shore.
other|Library displays a printer's [press] upstairs|Visitors can take home a single inked [leaf].

sports|Junior [diver] wins a regional title|Judges awarded top marks for the final [twist].
sports|Wanderers name a new [coach] before the derby|Players welcomed the appointment at the training [camp].
entertainment|Dance [troupe] stages a rooftop premiere|The opening scene unfolds beneath a paper [moon].
entertainment|Street [band] records a benefit single|The drummer used a biscuit [tin] on the chorus.
current_affairs|Harbour board backs a freight [rail] spur|The plan includes a sheltered loading [dock].
current_affairs|Builders trial a low-cost [brick] on site|The recipe replaces imported clay with local [shale].
other|Park volunteers mark a new [trail] through marshland|Walkers can borrow a printed [guide] at the gate.
other|Aquarium welcomes its first [skate] hatchling|Keepers found the egg case under a flat [stone].

sports|Eastgate [bowler] takes five wickets before lunch|The captain kept a second [slip] in place.
sports|City [skater] qualifies for the winter final|A late change of [blade] helped on the soft ice.
entertainment|Gallery opens a [mural] painted by apprentices|The artists mixed a deep blue from powdered [indigo].
entertainment|Local [comic] sells out the pier pavilion|The finale uses a rubber [stamp] borrowed from the box office.
current_affairs|Treasury expands its repair [grant] for tenants|Applicants can submit a signed [lease] at the library.
current_affairs|Engineers test a flood [sensor] under the bridge|The unit sends readings through a rooftop [radio].
other|Islanders rescue a stranded [seal] at low tide|Wardens used a canvas [sling] for the lift.
other|Archive buys a weaver's [loom] at auction|The original owner tucked a [diary] inside its frame.

sports|School [sprinter] breaks the indoor record|The runner trained on a disused goods [ramp].
sports|County opens its first public [rink]|The inaugural match used a bright orange [puck].
entertainment|Silent [drama] wins the waterfront jury prize|The lead performs the last scene behind a lace [veil].
entertainment|Jazz [quartet] packs the old sorting office|A muted [horn] opens the second set.
current_affairs|Council sets a cap on market [rent]|Traders can appeal to an independent [panel].
current_affairs|Station installs a solar [array] above the platform|A wall display tracks the power in each [cell].
other|Orchard revives a rare winter [pear]|Gardeners took cuttings from a surviving [tree].
other|Observatory tracks an icy [comet] at dawn|Visitors watched its tail through a violet [lens].

sports|Cricket [keeper] seals the county semifinal|The winning dismissal followed a sharp [turn] off the pitch.
sports|Harbour [rowers] win the floodlit sprint|The crew repaired a cracked [oar] before the start.
entertainment|Children's [ballet] takes over the ferry hall|A painted [swan] carries the youngest dancer onstage.
entertainment|Folk [singer] headlines the lantern parade|The encore pairs her voice with a hand [drum].
current_affairs|Council funds a mobile [clinic] for hill villages|Nurses will travel in a converted postal [van].
current_affairs|Engineers fit a tidal [rotor] beneath the quay|A steel [cable] carries the first power ashore.
other|Dig uncovers a bronze [mirror] beside the baths|A small amber [bead] lay against its handle.
other|Keepers welcome a young [heron] to the reserve|The bird built its first nest in a leaning [alder].

sports|City [archer] tops the junior rankings|The final arrow split a yellow [ring].
sports|United reach the [final] after a shootout|The decisive kick clipped the left [post].
entertainment|Radio [serial] returns with a harbour mystery|The opening episode follows a missing [pilot].
entertainment|Festival honours a costume [maker] at closing night|The winning dress features a collar of silver [mesh].
current_affairs|Town tests a single travel [card] on buses|Riders can load credit at a station [kiosk].
current_affairs|Council buys an electric [fleet] for deliveries|Each vehicle charges beside the freight [depot].
other|Restorers lift a Roman [tile] from the riverbank|The pattern shows a fox chasing a [hare].
other|Hill farm opens a public [hide] for birdwatchers|Visitors spotted a hunting [kite] on opening day.

sports|Village [eleven] lifts the winter cricket cup|The winning shot sailed beyond the boundary [rope].
sports|Local [boxer] claims a junior title on points|A quick left [hook] decided the final round.
entertainment|Studio opens its winter [slate] with an island comedy|The story follows a stranded wedding [guest].
entertainment|Concert brings a lost [waltz] back to the ballroom|The solo was arranged for a wooden [flute].
current_affairs|Town pilots a repair [credit] for broken appliances|Residents redeem the voucher with a till [code].
current_affairs|Library launches a public [server] for local records|The first upload is a scanned harbour [map].
other|Museum identifies a fossil [shark] from the quarry|A serrated [tooth] matched the archive drawing.
other|Botanic garden rescues a rare [orchid] from a building site|A padded [tray] protected the roots in transit.
""".strip().split("\n\n")


def unpack(sentence):
    key, = re.findall(r"\[([a-z]+)\]", sentence)
    return sentence.replace("[", "").replace("]", ""), key.upper()


def edition(index, submission_date):
    day = (submission_date - timedelta(days=8-index)).isoformat()
    articles = []
    for n, line in enumerate(EDITIONS[index].splitlines(), 1):
        topic, headline, detail = line.split("|")
        title, lead = unpack(headline)
        body, extra = unpack(detail)
        articles.append(dict(title=title, body=body, topic=topic, candidates=[lead, extra],
                             published_date=day, url=f"https://example.invalid/{day}/{n}"))
    return articles
