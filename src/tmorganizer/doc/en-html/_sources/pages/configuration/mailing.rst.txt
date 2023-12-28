*******************
E-Mail notification
*******************

The TMOrganizer offers a way to notify students per e-mail about its future
assignments.

Functionality
=============

Three conditions should be fulfilled for a successful electronic notification:

-  The data to about your own mailbox has to be set correctly in the
   `Settings <email>`.
-  Student email addresses have to be registered in the 
   `/pages/administration/students`. I advise to always ask for the students
   permission, before saving or adding any email address.
-  No notifications can be sent for past assignments or assignments whose
   meeting is locked in the `/pages/elements/mainview`.

The notification itself can be send manually over the context menus of
`/pages/elements/mainview` and `/pages/administration/assignments`, or by
clicking on the notification button in the `/pages/elements/toolbar`. If you
have already notified a student, a dialog box will pop up and ask whether you
want to send again.

.. _notify_dlg:

Notification dialog
-------------------

This dialog is opened each time you start an e-mail-notification. It shows a
summary of all manually or automatically chosen students and gives you a last
option to decide explicit, which student you really want to notify. Optionally
you can notify the assistants with ``Cc`` and/or attach a global comment to the
outgoing notifications.

Your mailbox password is automatically taken from the Settings (if set there) or
you can set/edit it directly in the password field of the dialog (the change
made will be saved temporarily for this instance only).

If defined in the Settings, an iCalendar-file (``.ics``) is attached to all
outgoing notifications.

Signaling of pending notifications
-----------------------------------

The automatic under the Toolbar searches for all future assignments (past
assignments are excluded). The option `Check period <check_period>` in
the Settings allows you to set a from-to time preference. The automatic ignores
students without an email-address.
