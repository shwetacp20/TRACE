       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOAN-SCHEDULE.
       AUTHOR. TRACE VERIFIER SAMPLE.
      *>----------------------------------------------------------------
      *> Synthetic OPEN-SOURCE sample (MIT). Fixed-width loan schedule
      *> demonstrating ROUNDED vs non-ROUNDED arithmetic, month-end and
      *> leap-year date clamping, and an unreached legacy paragraph.
      *>----------------------------------------------------------------
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT INPUT-FILE  ASSIGN TO WS-IN-FILE
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT OUTPUT-FILE ASSIGN TO WS-OUT-FILE
               ORGANIZATION IS LINE SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  INPUT-FILE.
       01  INPUT-RECORD              PIC X(80).
       FD  OUTPUT-FILE.
       01  OUTPUT-RECORD             PIC X(90).

       WORKING-STORAGE SECTION.
       01  WS-FILES.
           05 WS-IN-FILE             PIC X(256).
           05 WS-OUT-FILE            PIC X(256).
       01  WS-FLAGS.
           05 WS-EOF                 PIC X VALUE "N".
           05 WS-ERROR-CODE          PIC 9 VALUE 0.

       01  IN-RECORD.
           05 IN-LOAN-ID             PIC X(8).
           05 IN-BORROWER            PIC X(20).
           05 IN-PRINCIPAL           PIC 9(7)V99.
           05 IN-ANNUAL-RATE         PIC 9(2)V9999.
           05 IN-TERM-MONTHS         PIC 9(3).
           05 IN-START-DATE          PIC 9(8).
           05 IN-FEE-CODE            PIC 9(1).
           05 FILLER                 PIC X(25).

       01  OUT-RECORD-GROUP.
           05 OUT-LOAN-ID            PIC X(8).
           05 OUT-BORROWER           PIC X(20).
           05 OUT-STATUS             PIC X(2).
           05 OUT-MONTHLY-INT        PIC 9(7)V99.
           05 OUT-ORIGINATION-FEE    PIC 9(7)V99.
           05 OUT-TOTAL-DUE          PIC 9(9)V99.
           05 OUT-FIRST-DUE-DATE     PIC 9(8).
           05 OUT-MATURITY-DATE      PIC 9(8).
           05 OUT-ERROR-CODE         PIC 9(1).
           05 FILLER                 PIC X(14).

       01  WS-CALC.
           05 WS-MONTHLY-INT         PIC 9(7)V99 VALUE ZERO.
           05 WS-FEE                 PIC 9(7)V99 VALUE ZERO.
           05 WS-FEE-RATE            PIC 9(2)V9999 VALUE ZERO.
           05 WS-TOTAL-DUE           PIC 9(9)V99 VALUE ZERO.
           05 WS-RESTRUCTURE-FEE     PIC 9(7)V99 VALUE ZERO.

       01  WS-DATE-WORK.
           05 WS-YEAR                PIC 9(4).
           05 WS-MONTH               PIC 9(2).
           05 WS-DAY                 PIC 9(2).
           05 WS-MAX-DAY             PIC 9(2).
           05 WS-ADD-MONTHS          PIC 9(3).
           05 WS-TOTAL-MONTHS        PIC 9(7).
           05 WS-DEST-YEAR           PIC 9(4).
           05 WS-DEST-MONTH          PIC 9(2).
           05 WS-DEST-DAY            PIC 9(2).
           05 WS-RESULT-DATE         PIC 9(8).

       PROCEDURE DIVISION.
       0000-MAIN.
           MOVE SPACES TO WS-IN-FILE WS-OUT-FILE
           ACCEPT WS-IN-FILE FROM ENVIRONMENT "COBOL_INPUT"
           ACCEPT WS-OUT-FILE FROM ENVIRONMENT "COBOL_OUTPUT"
           IF WS-IN-FILE = SPACES
               MOVE "loan_schedule_input.dat" TO WS-IN-FILE
           END-IF
           IF WS-OUT-FILE = SPACES
               MOVE "loan_schedule_output.dat" TO WS-OUT-FILE
           END-IF
           OPEN INPUT INPUT-FILE
           OPEN OUTPUT OUTPUT-FILE
           PERFORM UNTIL WS-EOF = "Y"
               READ INPUT-FILE INTO IN-RECORD
                   AT END MOVE "Y" TO WS-EOF
                   NOT AT END PERFORM 1000-PROCESS-RECORD
               END-READ
           END-PERFORM
           CLOSE INPUT-FILE
           CLOSE OUTPUT-FILE
           STOP RUN.

       1000-PROCESS-RECORD.
           MOVE 0 TO WS-ERROR-CODE
           MOVE ZERO TO WS-MONTHLY-INT WS-FEE WS-TOTAL-DUE
           MOVE SPACES TO OUT-RECORD-GROUP
           MOVE IN-LOAN-ID TO OUT-LOAN-ID
           MOVE IN-BORROWER TO OUT-BORROWER

           PERFORM 2000-VALIDATE-RECORD
           IF WS-ERROR-CODE NOT = 0
               MOVE "ER" TO OUT-STATUS
               MOVE WS-ERROR-CODE TO OUT-ERROR-CODE
               MOVE ZERO TO OUT-MONTHLY-INT OUT-ORIGINATION-FEE
                   OUT-TOTAL-DUE OUT-FIRST-DUE-DATE OUT-MATURITY-DATE
               MOVE OUT-RECORD-GROUP TO OUTPUT-RECORD
               WRITE OUTPUT-RECORD
               EXIT PARAGRAPH
           END-IF

           PERFORM 3000-COMPUTE-AMOUNTS

           MOVE 1 TO WS-ADD-MONTHS
           PERFORM 4000-ADD-MONTHS-CLAMP
           MOVE WS-RESULT-DATE TO OUT-FIRST-DUE-DATE

           MOVE IN-TERM-MONTHS TO WS-ADD-MONTHS
           PERFORM 4000-ADD-MONTHS-CLAMP
           MOVE WS-RESULT-DATE TO OUT-MATURITY-DATE

           MOVE "OK" TO OUT-STATUS
           MOVE WS-MONTHLY-INT TO OUT-MONTHLY-INT
           MOVE WS-FEE TO OUT-ORIGINATION-FEE
           MOVE WS-TOTAL-DUE TO OUT-TOTAL-DUE
           MOVE 0 TO OUT-ERROR-CODE
           MOVE OUT-RECORD-GROUP TO OUTPUT-RECORD
           WRITE OUTPUT-RECORD.

       2000-VALIDATE-RECORD.
           IF IN-LOAN-ID = SPACES
               MOVE 1 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF
           IF IN-TERM-MONTHS < 1 OR IN-TERM-MONTHS > 360
               MOVE 2 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF
           MOVE IN-START-DATE(1:4) TO WS-YEAR
           MOVE IN-START-DATE(5:2) TO WS-MONTH
           MOVE IN-START-DATE(7:2) TO WS-DAY
           IF WS-MONTH < 1 OR WS-MONTH > 12
               MOVE 3 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF
           PERFORM 4500-MAX-DAY-IN-MONTH
           IF WS-DAY < 1 OR WS-DAY > WS-MAX-DAY
               MOVE 3 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF
           IF IN-FEE-CODE > 2
               MOVE 4 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF.

       3000-COMPUTE-AMOUNTS.
      *> Monthly interest uses ROUNDED (half-up).
           COMPUTE WS-MONTHLY-INT ROUNDED =
               IN-PRINCIPAL * (IN-ANNUAL-RATE / 100) / 12
      *> Origination fee intentionally omits ROUNDED (truncation).
           EVALUATE IN-FEE-CODE
               WHEN 0
                   MOVE ZERO TO WS-FEE-RATE
               WHEN 1
                   MOVE 1.2500 TO WS-FEE-RATE
               WHEN 2
                   MOVE 2.5000 TO WS-FEE-RATE
               WHEN OTHER
                   MOVE ZERO TO WS-FEE-RATE
           END-EVALUATE
           COMPUTE WS-FEE = IN-PRINCIPAL * (WS-FEE-RATE / 100)
           COMPUTE WS-TOTAL-DUE = IN-PRINCIPAL + WS-MONTHLY-INT + WS-FEE.

       4000-ADD-MONTHS-CLAMP.
           MOVE IN-START-DATE(1:4) TO WS-YEAR
           MOVE IN-START-DATE(5:2) TO WS-MONTH
           MOVE IN-START-DATE(7:2) TO WS-DAY
           COMPUTE WS-TOTAL-MONTHS =
               (WS-YEAR * 12) + (WS-MONTH - 1) + WS-ADD-MONTHS
           COMPUTE WS-DEST-YEAR = FUNCTION INTEGER-PART(WS-TOTAL-MONTHS / 12)
           COMPUTE WS-DEST-MONTH =
               WS-TOTAL-MONTHS - (WS-DEST-YEAR * 12) + 1
           MOVE WS-DEST-YEAR TO WS-YEAR
           MOVE WS-DEST-MONTH TO WS-MONTH
           PERFORM 4500-MAX-DAY-IN-MONTH
           IF WS-DAY > WS-MAX-DAY
               MOVE WS-MAX-DAY TO WS-DEST-DAY
           ELSE
               MOVE WS-DAY TO WS-DEST-DAY
           END-IF
           COMPUTE WS-RESULT-DATE =
               (WS-DEST-YEAR * 10000) + (WS-DEST-MONTH * 100) + WS-DEST-DAY.

       4500-MAX-DAY-IN-MONTH.
           EVALUATE WS-MONTH
               WHEN 1 WHEN 3 WHEN 5 WHEN 7 WHEN 8 WHEN 10 WHEN 12
                   MOVE 31 TO WS-MAX-DAY
               WHEN 4 WHEN 6 WHEN 9 WHEN 11
                   MOVE 30 TO WS-MAX-DAY
               WHEN 2
                   IF (FUNCTION MOD(WS-YEAR, 4) = 0
                       AND FUNCTION MOD(WS-YEAR, 100) NOT = 0)
                       OR FUNCTION MOD(WS-YEAR, 400) = 0
                       MOVE 29 TO WS-MAX-DAY
                   ELSE
                       MOVE 28 TO WS-MAX-DAY
                   END-IF
               WHEN OTHER
                   MOVE 31 TO WS-MAX-DAY
           END-EVALUATE.

       9900-LEGACY-RESTRUCTURE.
      *> Unreached legacy paragraph: normal batch input never calls it.
           COMPUTE WS-RESTRUCTURE-FEE ROUNDED = IN-PRINCIPAL * 0.015.
