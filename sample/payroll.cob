       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYROLL-CALC.
       AUTHOR. TRACE VERIFIER SAMPLE.
      *>----------------------------------------------------------------
      *> Synthetic OPEN-SOURCE sample (MIT). Fixed-width payroll batch
      *> demonstrating signed PIC S9(5)V99 adjustments, non-ROUNDED
      *> COMPUTE truncation, and PIC 9(5)V99 size-overflow truncation.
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
           05 IN-EMP-ID              PIC X(8).
           05 IN-EMP-NAME            PIC X(20).
           05 IN-HOURS               PIC 9(3)V99.
           05 IN-RATE                PIC 9(3)V99.
           05 IN-BONUS-PCT           PIC 9(2)V99.
           05 IN-ADJUSTMENT          PIC S9(5)V99.
           05 FILLER                 PIC X(31).

       01  OUT-RECORD-GROUP.
           05 OUT-EMP-ID             PIC X(8).
           05 OUT-EMP-NAME           PIC X(20).
           05 OUT-STATUS             PIC X(2).
           05 OUT-GROSS-PAY          PIC 9(5)V99.
           05 OUT-BONUS              PIC 9(5)V99.
           05 OUT-ADJUSTMENT         PIC S9(5)V99.
           05 OUT-NET-PAY            PIC S9(5)V99.
           05 OUT-ERROR-CODE         PIC 9(1).
           05 FILLER                 PIC X(31).

       01  WS-WORK.
           05 WS-GROSS               PIC 9(5)V99 VALUE ZERO.
           05 WS-BONUS               PIC 9(5)V99 VALUE ZERO.
           05 WS-NET                 PIC S9(5)V99 VALUE ZERO.

       PROCEDURE DIVISION.
       0000-MAIN.
           MOVE SPACES TO WS-IN-FILE WS-OUT-FILE
           ACCEPT WS-IN-FILE FROM ENVIRONMENT "COBOL_INPUT"
           ACCEPT WS-OUT-FILE FROM ENVIRONMENT "COBOL_OUTPUT"
           IF WS-IN-FILE = SPACES
               MOVE "payroll_input.dat" TO WS-IN-FILE
           END-IF
           IF WS-OUT-FILE = SPACES
               MOVE "payroll_output.dat" TO WS-OUT-FILE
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
           MOVE ZERO TO WS-GROSS WS-BONUS WS-NET
           MOVE SPACES TO OUT-RECORD-GROUP
           MOVE IN-EMP-ID TO OUT-EMP-ID
           MOVE IN-EMP-NAME TO OUT-EMP-NAME
           MOVE IN-ADJUSTMENT TO OUT-ADJUSTMENT

           PERFORM 2000-VALIDATE-RECORD
           IF WS-ERROR-CODE NOT = 0
               MOVE "ER" TO OUT-STATUS
               MOVE WS-ERROR-CODE TO OUT-ERROR-CODE
               MOVE ZERO TO OUT-GROSS-PAY OUT-BONUS OUT-NET-PAY
               MOVE OUT-RECORD-GROUP TO OUTPUT-RECORD
               WRITE OUTPUT-RECORD
               EXIT PARAGRAPH
           END-IF

           PERFORM 3000-COMPUTE-GROSS-AND-BONUS
           PERFORM 4000-COMPUTE-NET-PAY

           MOVE "OK" TO OUT-STATUS
           MOVE WS-GROSS TO OUT-GROSS-PAY
           MOVE WS-BONUS TO OUT-BONUS
           MOVE WS-NET TO OUT-NET-PAY
           MOVE 0 TO OUT-ERROR-CODE
           MOVE OUT-RECORD-GROUP TO OUTPUT-RECORD
           WRITE OUTPUT-RECORD.

       2000-VALIDATE-RECORD.
           IF IN-EMP-ID = SPACES
               MOVE 1 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF
           IF IN-HOURS > 300.00
               MOVE 2 TO WS-ERROR-CODE
               EXIT PARAGRAPH
           END-IF.

       3000-COMPUTE-GROSS-AND-BONUS.
      *> Deliberately omit ROUNDED: fractional cents are truncated.
      *> Also WS-GROSS is PIC 9(5)V99 (max 99999.99), so large
      *> hours * rate truncates the high-order digit on overflow.
           COMPUTE WS-GROSS = IN-HOURS * IN-RATE
           COMPUTE WS-BONUS = WS-GROSS * (IN-BONUS-PCT / 100).

       4000-COMPUTE-NET-PAY.
           COMPUTE WS-NET = WS-GROSS + WS-BONUS + IN-ADJUSTMENT.
