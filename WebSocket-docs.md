WebSocket URL

wss://smartapisocket.angelone.in/smart-stream

Features

  Simplified and consistent request (JSON) and response (binary) structure.

  Simplified heartbeat message and response.

  Each client code (Angel One trading account id) can have up to three concurrent

WebSocket connection

  No need to kill the connection and reconnect for subscribing and unsubscribing. The

existing open connection can be used to subs and unsubs in real-time

  Any failure in subscription requests will not impact existing subscriptions and the client

will continue to get the feed.

  If the client sends an unsubs request for the tokens which are not subscribed then the

system will gracefully ignore the request without impacting the feed for currently subscribed
tokens

  The total limit/quota of token subscriptions is 1000 per WebSocket session.

For example: If the client subscribes to Infosys NSE with LTP, Quote, and SnapQuote mode
then this will be counted as 3 subscriptions.

Duplicate subscriptions to the same token and mode will be gracefully ignored and will not
be counted towards the quota

  The client will receive one tick per token_mode combination

For example: If the client subscribes to Infosys NSE with LTP, Quote, and SnapQuote mode
then 1 tick will be published for each mode, containing respective fields.

The recommendation is to subscribe to one mode at a time for a token.

Request Headers for Authentication

Field

Mandatory  Description

Authorization

Yes

jwt auth token received from Login API

x-api-key

Yes

API key

x-client-code

Yes

client code (Angel Onetrading account id)

x-feed-token

Yes

feed token received fromLogin API

Response Headers for Authentication Errors

Field

Mandatory  Description

Valid Values

x-error-
message

No

Along with
HTTP status
code 401, the
responseheader
will contain
textual
description of
why auth failed.

Invalid Header - Invalid Auth token

Invalid Header - Invalid Client Code

Invalid Header - Invalid API Key Invalid

Field

Mandatory  Description

Valid Values

Header - Invalid Feed Token

For Users using Browser Based clients for websocket

For users using browser based clients for websocket streaming, please append the query
params in the url in the given format to make connection

wss://smartapisocket.angelone.in/smart-stream?clientCode=&feedToken=&apiKey=

Query Param  Mandatory  Description

clientCode

Yes

Angel One Client Code

feedToken

Yes

feedToken received in login response

apiKey

Yes

Your API Key

Note : Please note that all error handling and status codes will remain the same.

Heartbeat message

  The client must send a heartbeat message for each WebSocket connection every 30 sec to

keep the connection alive.

  Heartbeat request (text):

ping

  Heartbeat response (text):

pong

Request Contract

JSON Request

Sample

{

     "correlationID": "abcde12345",

     "action": 1,

     "params": {

          "mode": 1,

          "tokenList": [

               {

                    "exchangeType": 1,

                    "tokens": [

                         "10626",

                         "5290"

                    ]

               },

               {

                    "exchangeType": 5,

                    "tokens": [

                         "234230",

                         "234235",

                         "234219"

                    ]

               }

          ]

     }

}

Field Description

Field

Type

Mandatory
(M) /
Optional(O
)

Description

Valid Values

correlationID

String

O

A 10 character
alphanumeric
ID client may
provide which
will be
returned by
the server in
error response
to indicate
which request
generated
error
response.

Clients can use
this optional
ID for tracking
purposes

Field

Type

Mandatory
(M) /
Optional(O
)

Description

Valid Values

between
request and
corresponding
error
response.

action

Integer

M

action

params

JSON Object  M

1 (Subscribe)

0
(Unsubscribe
)

mode

Integer

M

1 (LTP)

Subscription
Type as per
this.

2 (Quote)

3 (Snap
Quote)

Field

Type

Mandatory
(M) /
Optional(O
)

Description

Valid Values

tokenList[]

array of
JSONObject
s

M

list of tokens
per exchange

1 (nse_cm)

2 (nse_fo)

3 (bse_cm)

tokenList[].exchangeTyp
e

Integer

M

exchange type

4 (bse_fo)

5 (mcx_fo)

7 (ncx_fo)

13 (cde_fo)

Field

Type

Mandatory
(M) /
Optional(O
)

Description

Valid Values

tokenList[].tokens

List of
Strings

M

tokens to
subscribe.Refe
r Master Scrip
for token by
stock

Response Contract for LTP, Quote and Snap Quote mode

Response is in binary format with Little Endian byte order.

Section-1) Payload

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

1

Subscription
Mode

byte/int8

1

0

Subscription
Type such as
LTP, Quote,
Snap Quote

1 (LTP)

2 (Quote)

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

2

Exchange
Type

byte/int8

1

1

3 (Snap
Quote)

1
(nse_cm)

2 (nse_fo)

3
(bse_cm)

4 (bse_fo)

5 (mcx_fo)

7 (ncx_fo)

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

13
(cde_fo)

3

Token

byte array

25

2

4

5

Sequence
Number

int64/long

8

27

Exchange
Timestamp

int64/long

8

35

Token Id in
characters
encoded as
byte array.
One byte
represents
one utf-8
encoded
character.

Null char
signifies the
end of
characters
i.e. \0000u in
Java

Exchange
feed
timestamp in

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

epoch
milliseconds

All prices are
in paise. For
currencies,
the int 32
price values
should be
divided by
10000000.0
to obtain
four decimal
places. For
everything
else, the
price values
should be
divided by
100.

Last Traded
Price
(LTP)(If
mode is ltp,
the packet
ends
here.packet
size = 51
bytes)

int32

8

43

Last traded
quantity

Average
traded price

Volume
traded for
the day

int64/long

8

51

int64/long

8

59

int64/long

8

67

6

7

8

9

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

10

Total buy
quantity

11

Total sell
quantity

12

Open price
of the day

13

High price
of the day

double

8

75

double

8

83

int64/long

8

91

int64/long

8

99

14

Low price of
the day

int64/long

8

107

15

Close
price(If
mode is
quote,the
packet ends
here.packet
size = 123
bytes)

int64/long

8

115

16

Last traded
timestamp

int64/long

8

123

17

Open
Interest

18  Open

Interest

int64/long

8

131

double

8

139

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

change %
(this is a
dummy
field.
contains
garbage
value)

19

Best Five
Data

20

Upper
circuit limit

21

Lower
circuit limit

22

52 week
high price

23

52 week
low price(If
mode is
snapquote,
the packet

Array
containing
10
packets.
Each
packet
having 20
bytes.

200

147

8

8

8

347

355

363

8

371

sequence of
best five buys
data,followed
by best five
sells.(refer
Section-2)
Best Five
Data)

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

ends here.
packet size
= 379 bytes)

NOTE - Sequence number for index feed is not available. please ignore the sequence number
for index feed in the websocket response.

Section-2) Best Five Data

Field

DataType

Size
(in
bytes)

Field Start
Position(Index
in Byte Array)

Description

Valid
Values

Buy/Sell
Flag

int16

2

0

Flag to indicate whether
this packet is for buy or sell
data

1
(buy)

0 (sell)

Quantity

int64

Price

int64

Number
of
Orders

int16

8

8

2

2

10

18

Buy/Sell Quantity

Buy/Sell Price

Buy/Sell Orders

Error Response

Sample

{

     "correlationID": "abcde12345",

     "errorCode": "E1002",

     "errorMessage": "Invalid Request. Subscription Limit Exceeded"

}

Error Codes

Error Code

E1001

E1002

Error Message

Invalid Request Payload.

Invalid Request. Subscription Limit
Exceeded.

