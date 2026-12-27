# Incident Report: Network Outage

Incident report · Edition 5 · 2030-09

Reference: PELS network fault, reported by the duty librarian at Harbour Street Central. Prepared by the systems officer for the Head of Library Service and copied to the council's information technology team. The purpose of this report is to set out what failed, how it was dealt with and what should change.

Background. The library network links Harbour Street Central with the branches at Fennel Road, Saltings and Upper Cray. Traffic from the branches passes through a central switch cabinet in the basement of the Central building before reaching the council's data connection. The catalogue, public computers, staff email, room bookings and the telephone handsets at two branches all depend on this route. The cabinet shares a small room with the old newspaper store and is cooled by a wall mounted unit.

Discovery. The first report came from a member of staff who found that the public computers were showing a connection warning. Calls from the branches followed, made on mobile telephones where the desk handsets were silent. The systems officer attended the basement and found the main switch with all its port lights dark and its power indicator blinking amber. The room was noticeably warm and the cooling unit was not running.

Immediate action. The door to the newspaper store was propped open and a floor fan brought down from the staff room. The switch was powered off and left to cool. On restarting it failed to complete its start-up sequence on two attempts. The council's technicians were contacted and agreed to bring a replacement from their own stores. The old configuration had been saved to a file in the spring, which made it possible to load settings onto the replacement without rebuilding them from memory. Two port assignments had changed since that file was made and were corrected by hand.

Public communication. Notices were placed on the doors and at each desk explaining that computer sessions were unavailable. Readers with booked sessions were offered another time. A short message was posted on the council website by the communications team. Several people who had come to complete online forms were directed to the customer service point at the Town Hall.

The lending system went offline at 9.40 am across all branches and was restored at 4.10 pm the same day. Loans were recorded on paper slips and entered the following morning.

Cause. Examination of the failed switch by the council's technicians indicates that its internal power supply had broken down. The unit was eight years old. The cooling unit in the room had tripped its own fuse at some earlier point, and because nobody works in the basement routinely, this had not been noticed. Heat is considered the most likely contributor to the failure, although age alone could account for it. There is no evidence of interference, malicious activity or any loss of personal data.

What went well. Staff at the branches reported the problem quickly and kept readers informed. The saved configuration file saved a considerable amount of work. The council technicians had a suitable spare and responded helpfully.

What should improve. The configuration file was out of date and was held only on the systems officer's laptop. There is no temperature alarm in the cabinet room. The list of branch mobile numbers pinned in the office still included a person who has left the service.

Recommendations. First, fit a temperature sensor in the cabinet room that sends an alert to the systems officer and the facilities officer. Second, save the switch configuration after every change and keep a copy on the council's shared storage. Third, add the cooling unit to the planned maintenance schedule. Fourth, hold one spare switch within the library service or confirm in writing that the council will do so. Fifth, revise the contact list twice a year. The systems officer will report progress on these at the next quarterly service meeting.
