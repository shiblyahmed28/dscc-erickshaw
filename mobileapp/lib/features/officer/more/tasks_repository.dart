import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/api/api_client.dart';
import '../../../core/api/signed_in_client.dart';
import '../../../core/models/officer.dart';

class TasksRepository {
  const TasksRepository(this._client);

  final ApiClient _client;

  Future<List<OfficerTask>> open() async {
    final body = (await _client.get('mobile/tasks/'))! as Map;
    return [
      for (final task in body['results'] as List)
        OfficerTask.fromJson((task as Map).cast<String, dynamic>()),
    ];
  }
}

final tasksRepositoryProvider = Provider<TasksRepository>(
  (ref) => TasksRepository(ref.watch(apiClientProvider)),
);

final tasksProvider = FutureProvider.autoDispose<List<OfficerTask>>(
  (ref) => ref.watch(tasksRepositoryProvider).open(),
);
