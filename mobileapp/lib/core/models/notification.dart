/// One message of the citizen's inbox, in the language it was sent in.
class InboxMessage {
  const InboxMessage({
    required this.id,
    required this.subject,
    required this.body,
    required this.link,
    required this.createdAt,
    required this.read,
  });

  final String id;
  final String subject;
  final String body;

  /// The full web address of the page it is about; may be empty.
  final String link;
  final String createdAt;
  final bool read;

  InboxMessage asRead() => InboxMessage(
    id: id,
    subject: subject,
    body: body,
    link: link,
    createdAt: createdAt,
    read: true,
  );

  factory InboxMessage.fromJson(Map<String, dynamic> json) => InboxMessage(
    id: json['id'] as String,
    subject: json['subject'] as String? ?? '',
    body: json['body'] as String? ?? '',
    link: json['link'] as String? ?? '',
    createdAt: json['created_at'] as String,
    read: json['read_at'] != null,
  );
}

/// `GET /citizen/notifications/`: the newest messages.
class Inbox {
  const Inbox({required this.unread, required this.messages});

  final int unread;
  final List<InboxMessage> messages;

  factory Inbox.fromJson(Map<String, dynamic> json) => Inbox(
    unread: json['unread'] as int,
    messages: [
      for (final item in json['results'] as List)
        InboxMessage.fromJson((item as Map).cast<String, dynamic>()),
    ],
  );
}
