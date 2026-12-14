import 'dart:io';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/network/api_client.dart';
import '../../models/incident.dart';
import '../../models/incident_media.dart';
import '../../services/incident_service.dart';
import '../../services/location_service.dart';
import 'incident_result_screen.dart';

/// Screen enabling citizens to report a new emergency incident with optional image attachment.
class ReportIncidentScreen extends StatefulWidget {
  final IncidentService? incidentService;
  final LocationService? locationService;
  final ImagePicker? imagePicker;
  final XFile? initialImage;

  const ReportIncidentScreen({
    super.key,
    this.incidentService,
    this.locationService,
    this.imagePicker,
    this.initialImage,
  });

  @override
  State<ReportIncidentScreen> createState() => _ReportIncidentScreenState();
}

class _ReportIncidentScreenState extends State<ReportIncidentScreen> {
  final _formKey = GlobalKey<FormState>();

  late final IncidentService _incidentService;
  late final LocationService _locationService;
  late final ImagePicker _imagePicker;

  final TextEditingController _titleController = TextEditingController();
  final TextEditingController _descriptionController = TextEditingController();
  final TextEditingController _addressController = TextEditingController();

  String? _selectedIncidentType;
  String _selectedSeverity = 'MEDIUM';

  SeverityPreviewResult? _aiSeverityPreview;
  bool _isAnalyzingSeverity = false;

  Position? _currentPosition;
  bool _isAcquiringLocation = false;

  XFile? _selectedImage;
  bool _isSubmitting = false;
  String _submitProgressText = 'Submitting report...';

  // Exactly matches backend IncidentType enum
  static const Map<String, String> _incidentTypeOptions = {
    'FIRE': 'Fire',
    'ROAD_ACCIDENT': 'Road Accident',
    'FLOOD': 'Flood',
    'MEDICAL_EMERGENCY': 'Medical Emergency',
    'CRIME': 'Crime',
    'BUILDING_COLLAPSE': 'Building Collapse',
    'OTHER': 'Other',
  };

  // Exactly matches backend IncidentSeverity enum
  static const Map<String, String> _severityOptions = {
    'LOW': 'Low',
    'MEDIUM': 'Medium',
    'HIGH': 'High',
    'CRITICAL': 'Critical',
  };

  @override
  void initState() {
    super.initState();
    _incidentService = widget.incidentService ?? IncidentService();
    _locationService = widget.locationService ?? LocationService();
    _imagePicker = widget.imagePicker ?? ImagePicker();
    _selectedImage = widget.initialImage;

    _detectInitialLocation();
  }

  @override
  void dispose() {
    _titleController.dispose();
    _descriptionController.dispose();
    _addressController.dispose();
    super.dispose();
  }

  Future<void> _detectInitialLocation() async {
    setState(() {
      _isAcquiringLocation = true;
    });

    try {
      final pos = await _locationService.getCurrentLocation();
      if (!mounted) return;
      setState(() {
        _currentPosition = pos;
        _isAcquiringLocation = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isAcquiringLocation = false;
      });
    }
  }

  bool _isSupportedExtension(String path) {
    final lower = path.toLowerCase();
    return lower.endsWith('.jpg') ||
        lower.endsWith('.jpeg') ||
        lower.endsWith('.png') ||
        lower.endsWith('.webp');
  }

  Future<void> _pickImage(ImageSource source) async {
    if (_isSubmitting) return;

    try {
      final picked = await _imagePicker.pickImage(
        source: source,
        imageQuality: 90,
      );

      // Camera or gallery cancellation produces null; return silently without error
      if (picked == null) return;

      if (!_isSupportedExtension(picked.path)) {
        _showErrorSnackBar(
          'Unsupported format. Please select a JPG, JPEG, PNG, or WEBP image.',
        );
        return;
      }

      final file = File(picked.path);
      if (await file.exists()) {
        final fileSize = await file.length();
        if (fileSize > 5 * 1024 * 1024) {
          _showErrorSnackBar(
            'Selected image exceeds the maximum permitted size of 5 MB.',
          );
          return;
        }
      }

      setState(() {
        _selectedImage = picked;
      });
    } catch (e) {
      final msg = e.toString().toLowerCase();
      if (msg.contains('permission') || msg.contains('denied')) {
        _showErrorSnackBar(
          source == ImageSource.camera
              ? 'Camera permission was denied. Please enable camera access in device settings.'
              : 'Photo library permission was denied. Please enable photo access in device settings.',
        );
      } else {
        _showErrorSnackBar(
          source == ImageSource.camera
              ? 'Failed to capture photo from camera: $e'
              : 'Failed to select image from gallery: $e',
        );
      }
    }
  }

  void _showImageSourcePicker() {
    if (_isSubmitting) return;

    showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
      builder: (BuildContext sheetContext) {
        final sheetTheme = Theme.of(sheetContext);
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 8),
                  child: Text(
                    'Select Photo Source',
                    style: sheetTheme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ),
                ListTile(
                  key: const Key('source_camera_tile'),
                  leading: const Icon(Icons.camera_alt_outlined),
                  title: const Text('Take Photo'),
                  subtitle: const Text('Capture incident using camera'),
                  onTap: () {
                    Navigator.pop(sheetContext);
                    _pickImage(ImageSource.camera);
                  },
                ),
                ListTile(
                  key: const Key('source_gallery_tile'),
                  leading: const Icon(Icons.photo_library_outlined),
                  title: const Text('Choose from Gallery'),
                  subtitle: const Text('Select an existing photo from library'),
                  onTap: () {
                    Navigator.pop(sheetContext);
                    _pickImage(ImageSource.gallery);
                  },
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  void _removeSelectedImage() {
    if (_isSubmitting) return;
    setState(() {
      _selectedImage = null;
    });
  }

  void _showErrorSnackBar(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: Colors.red.shade800,
      ),
    );
  }

  Future<void> _fetchSeveritySuggestion() async {
    final title = _titleController.text.trim();
    final description = _descriptionController.text.trim();

    if (title.isEmpty && description.isEmpty && _selectedIncidentType == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Please enter a title, description, or category to evaluate severity.'),
          duration: Duration(seconds: 2),
        ),
      );
      return;
    }

    setState(() {
      _isAnalyzingSeverity = true;
    });

    final preview = await _incidentService.analyzeSeverityPreview(
      title: title.isNotEmpty ? title : null,
      description: description.isNotEmpty ? description : null,
      incidentType: _selectedIncidentType,
    );

    if (!mounted) return;
    setState(() {
      _isAnalyzingSeverity = false;
      _aiSeverityPreview = preview;
    });
  }

  Future<void> _handleSubmit() async {
    if (_isSubmitting) return;

    if (!_formKey.currentState!.validate()) {
      return;
    }

    setState(() {
      _isSubmitting = true;
      _submitProgressText = 'Verifying coordinates...';
    });

    // 1. Acquire current coordinates if not already present
    Position? position = _currentPosition;
    if (position == null) {
      try {
        position = await _locationService.getCurrentLocation();
        if (mounted) {
          setState(() {
            _currentPosition = position;
          });
        }
      } on LocationServiceDisabledException catch (e) {
        if (!mounted) return;
        setState(() => _isSubmitting = false);
        _showLocationDialog(
          title: 'Location Services Disabled',
          message: e.message,
          actionLabel: 'Open Settings',
          onAction: () => _locationService.openLocationSettings(),
        );
        return;
      } on LocationPermissionPermanentlyDeniedException catch (e) {
        if (!mounted) return;
        setState(() => _isSubmitting = false);
        _showLocationDialog(
          title: 'Location Permission Required',
          message: e.message,
          actionLabel: 'App Settings',
          onAction: () => _locationService.openAppSettings(),
        );
        return;
      } catch (e) {
        if (!mounted) return;
        setState(() => _isSubmitting = false);
        _showErrorSnackBar('Unable to acquire device location: $e');
        return;
      }
    }

    // 2. Submit Incident to backend
    setState(() {
      _submitProgressText = 'Submitting incident report...';
    });

    final trimmedTitle = _titleController.text.trim();
    final trimmedDescription = _descriptionController.text.trim();
    final trimmedAddress = _addressController.text.trim();

    Incident createdIncident;
    try {
      createdIncident = await _incidentService.createIncident(
        title: trimmedTitle.isNotEmpty ? trimmedTitle : null,
        description: trimmedDescription.isNotEmpty ? trimmedDescription : null,
        incidentType: (_selectedIncidentType != null &&
                _selectedIncidentType!.trim().isNotEmpty)
            ? _selectedIncidentType!.trim()
            : null,
        severity: _selectedSeverity,
        latitude: position.latitude,
        longitude: position.longitude,
        address: trimmedAddress.isNotEmpty ? trimmedAddress : null,
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      _showErrorSnackBar('Report failed: ${e.message}');
      return;
    } catch (_) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      _showErrorSnackBar('Failed to connect to SWAYAM server. Please retry.');
      return;
    }

    // 3. Handle optional image upload
    IncidentMedia? uploadedMedia;
    String? mediaUploadError;

    if (_selectedImage != null) {
      setState(() {
        _submitProgressText = 'Uploading image & running AI analysis...';
      });

      try {
        uploadedMedia = await _incidentService.uploadIncidentMedia(
          incidentId: createdIncident.id,
          filePath: _selectedImage!.path,
        );
      } on ApiException catch (e) {
        mediaUploadError = e.statusCode == 413
            ? 'Image file exceeds maximum upload size (5 MB).'
            : e.message;
      } catch (e) {
        mediaUploadError = 'Network error during media attachment: $e';
      }
    }

    if (!mounted) return;
    setState(() => _isSubmitting = false);

    // 4. Navigate to Result screen showing incident and AI results
    Navigator.pushReplacement(
      context,
      MaterialPageRoute(
        builder: (_) => IncidentResultScreen(
          incident: createdIncident,
          media: uploadedMedia,
          localImagePath: _selectedImage?.path,
          mediaUploadError: mediaUploadError,
        ),
      ),
    );
  }

  Future<void> _showLocationDialog({
    required String title,
    required String message,
    required String actionLabel,
    required Future<bool> Function() onAction,
  }) async {
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        icon: const Icon(
          Icons.location_off_outlined,
          color: Colors.orange,
          size: 36,
        ),
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              Navigator.pop(context);
              onAction();
            },
            child: Text(actionLabel),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Report Emergency Incident'),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20.0),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                // Header guidance
                Text(
                  'Submit Incident Details',
                  style: theme.textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Provide verified information. Current GPS coordinates will be attached automatically.',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
                const SizedBox(height: 20),

                // 1. Incident Title
                TextFormField(
                  key: const Key('incident_title_field'),
                  controller: _titleController,
                  enabled: !_isSubmitting,
                  decoration: const InputDecoration(
                    labelText: 'Incident Title (Optional)',
                    hintText: 'e.g. Collision at Ring Road intersection',
                    prefixIcon: Icon(Icons.title),
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 16),

                // 2. Incident Type Dropdown
                DropdownButtonFormField<String?>(
                  key: const Key('incident_type_dropdown'),
                  initialValue: _selectedIncidentType,
                  decoration: const InputDecoration(
                    labelText: 'Incident Category (Optional)',
                    prefixIcon: Icon(Icons.category_outlined),
                    border: OutlineInputBorder(),
                  ),
                  items: [
                    const DropdownMenuItem<String?>(
                      value: null,
                      child: Text('Not specified'),
                    ),
                    ..._incidentTypeOptions.entries.map(
                      (e) => DropdownMenuItem<String?>(
                        value: e.key,
                        child: Text(e.value),
                      ),
                    ),
                  ],
                  onChanged: _isSubmitting
                      ? null
                      : (val) {
                          setState(() {
                            _selectedIncidentType = val;
                          });
                        },
                ),
                const SizedBox(height: 16),

                // 3. Severity Dropdown
                DropdownButtonFormField<String>(
                  key: const Key('incident_severity_dropdown'),
                  value: _selectedSeverity,
                  decoration: const InputDecoration(
                    labelText: 'Severity Level',
                    prefixIcon: Icon(Icons.speed_outlined),
                    border: OutlineInputBorder(),
                  ),
                  items: _severityOptions.entries
                      .map(
                        (e) => DropdownMenuItem<String>(
                          value: e.key,
                          child: Text(e.value),
                        ),
                      )
                      .toList(),
                  onChanged: _isSubmitting
                      ? null
                      : (val) {
                          if (val != null) {
                            setState(() {
                              _selectedSeverity = val;
                            });
                          }
                        },
                ),
                const SizedBox(height: 6),

                // AI Severity Advisor Section
                if (_isAnalyzingSeverity)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 6.0, horizontal: 4.0),
                    child: Row(
                      children: [
                        SizedBox(
                          width: 14,
                          height: 14,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        ),
                        SizedBox(width: 8),
                        Text(
                          'Evaluating incident text for severity advisory...',
                          style: TextStyle(fontSize: 12, color: Colors.blue),
                        ),
                      ],
                    ),
                  )
                else if (_aiSeverityPreview != null)
                  Container(
                    margin: const EdgeInsets.symmetric(vertical: 4),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.4),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(
                        color: _selectedSeverity != _aiSeverityPreview!.suggestedSeverity
                            ? Colors.orange.shade300
                            : Colors.blue.shade200,
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const Icon(Icons.auto_awesome, size: 16, color: Colors.indigo),
                            const SizedBox(width: 6),
                            Text(
                              'AI Advisory: ${_aiSeverityPreview!.suggestedSeverity}',
                              style: theme.textTheme.labelMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                                color: Colors.indigo.shade900,
                              ),
                            ),
                            const Spacer(),
                            Text(
                              '${(_aiSeverityPreview!.confidence * 100).round()}% confidence',
                              style: const TextStyle(fontSize: 11, color: Colors.grey),
                            ),
                          ],
                        ),
                        if (_aiSeverityPreview!.reasoning.isNotEmpty) ...[
                          const SizedBox(height: 4),
                          Text(
                            _aiSeverityPreview!.reasoning,
                            style: theme.textTheme.bodySmall?.copyWith(fontStyle: FontStyle.italic),
                          ),
                        ],
                        const SizedBox(height: 8),
                        Row(
                          children: [
                            if (_selectedSeverity != _aiSeverityPreview!.suggestedSeverity)
                              ElevatedButton.icon(
                                key: const Key('apply_ai_severity_button'),
                                style: ElevatedButton.styleFrom(
                                  visualDensity: VisualDensity.compact,
                                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                ),
                                icon: const Icon(Icons.check, size: 14),
                                label: Text('Apply ${_aiSeverityPreview!.suggestedSeverity}'),
                                onPressed: () {
                                  setState(() {
                                    _selectedSeverity = _aiSeverityPreview!.suggestedSeverity;
                                  });
                                },
                              )
                            else
                              const Text(
                                '✓ Applied to report',
                                style: TextStyle(
                                  fontSize: 12,
                                  color: Colors.green,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            const Spacer(),
                            TextButton(
                              style: TextButton.styleFrom(visualDensity: VisualDensity.compact),
                              onPressed: () {
                                setState(() {
                                  _aiSeverityPreview = null;
                                });
                              },
                              child: const Text('Dismiss', style: TextStyle(fontSize: 12)),
                            ),
                          ],
                        ),
                      ],
                    ),
                  )
                else
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton.icon(
                      key: const Key('get_ai_severity_button'),
                      icon: const Icon(Icons.auto_awesome_outlined, size: 16),
                      label: const Text('Get AI Severity Suggestion', style: TextStyle(fontSize: 12)),
                      onPressed: _isSubmitting ? null : _fetchSeveritySuggestion,
                    ),
                  ),
                const SizedBox(height: 16),

                // 4. Coordinates & GPS Card
                Card(
                  elevation: 0,
                  color: theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.5),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(8),
                    side: BorderSide(color: theme.colorScheme.outlineVariant),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14.0,
                      vertical: 12.0,
                    ),
                    child: Row(
                      children: [
                        Icon(
                          Icons.location_on,
                          color: _currentPosition != null
                              ? Colors.red.shade700
                              : Colors.grey,
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Incident GPS Coordinates',
                                style: theme.textTheme.labelMedium?.copyWith(
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              const SizedBox(height: 2),
                              if (_isAcquiringLocation)
                                const Text(
                                  'Acquiring GPS location...',
                                  style: TextStyle(fontSize: 12, color: Colors.blue),
                                )
                              else if (_currentPosition != null)
                                Text(
                                  '${_currentPosition!.latitude.toStringAsFixed(5)}, ${_currentPosition!.longitude.toStringAsFixed(5)}',
                                  style: const TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w500,
                                  ),
                                )
                              else
                                const Text(
                                  'Coordinates will be acquired upon submit',
                                  style: TextStyle(fontSize: 12, color: Colors.grey),
                                ),
                            ],
                          ),
                        ),
                        IconButton(
                          icon: const Icon(Icons.refresh, size: 20),
                          tooltip: 'Refresh Location',
                          onPressed: _isSubmitting ? null : _detectInitialLocation,
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 16),

                // 5. Address (Optional)
                TextFormField(
                  key: const Key('incident_address_field'),
                  controller: _addressController,
                  enabled: !_isSubmitting,
                  decoration: const InputDecoration(
                    labelText: 'Physical Address / Landmark (Optional)',
                    hintText: 'e.g. Near City Hospital Gate 2',
                    prefixIcon: Icon(Icons.place_outlined),
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 16),

                // 6. Description (Optional)
                TextFormField(
                  key: const Key('incident_description_field'),
                  controller: _descriptionController,
                  enabled: !_isSubmitting,
                  maxLines: 3,
                  decoration: const InputDecoration(
                    labelText: 'Description (Optional)',
                    hintText: 'Describe details, hazards, or injuries observed...',
                    alignLabelWithHint: true,
                    prefixIcon: Padding(
                      padding: EdgeInsets.only(bottom: 40),
                      child: Icon(Icons.description_outlined),
                    ),
                    border: OutlineInputBorder(),
                  ),
                ),
                const SizedBox(height: 20),

                // 7. Image Selection Section
                Text(
                  'Incident Photo (Optional)',
                  style: theme.textTheme.titleSmall?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Attach a photo for automated AI category classification (max 5 MB; JPG, PNG, WEBP).',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
                const SizedBox(height: 10),

                if (_selectedImage != null) ...[
                  Stack(
                    children: [
                      Container(
                        key: const Key('selected_image_preview'),
                        height: 200,
                        width: double.infinity,
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                            color: theme.colorScheme.outlineVariant,
                          ),
                        ),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(10),
                          child: File(_selectedImage!.path).existsSync()
                              ? Image.file(
                                  File(_selectedImage!.path),
                                  fit: BoxFit.cover,
                                )
                              : Container(
                                  color: Colors.grey.shade100,
                                  alignment: Alignment.center,
                                  child: Text(
                                    'Image: ${_selectedImage!.name}',
                                    style: const TextStyle(fontSize: 13),
                                  ),
                                ),
                        ),
                      ),
                      Positioned(
                        top: 8,
                        right: 8,
                        child: CircleAvatar(
                          backgroundColor: Colors.black.withValues(alpha: 0.6),
                          radius: 18,
                          child: IconButton(
                            icon: const Icon(
                              Icons.close,
                              color: Colors.white,
                              size: 18,
                            ),
                            tooltip: 'Remove photo',
                            onPressed: _isSubmitting ? null : _removeSelectedImage,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  TextButton.icon(
                    onPressed: _isSubmitting ? null : _showImageSourcePicker,
                    icon: const Icon(Icons.add_a_photo_outlined),
                    label: const Text('Change Selected Photo'),
                  ),
                ] else ...[
                  OutlinedButton.icon(
                    key: const Key('pick_image_button'),
                    onPressed: _isSubmitting ? null : _showImageSourcePicker,
                    icon: const Icon(Icons.add_a_photo_outlined),
                    label: const Text('Select Photo (Camera or Gallery)'),
                    style: OutlinedButton.styleFrom(
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                  ),
                ],

                const SizedBox(height: 28),

                // 8. Submit Button & Progress
                if (_isSubmitting) ...[
                  Column(
                    children: [
                      const CircularProgressIndicator(),
                      const SizedBox(height: 12),
                      Text(
                        _submitProgressText,
                        style: const TextStyle(
                          fontWeight: FontWeight.w600,
                          fontSize: 13,
                        ),
                      ),
                    ],
                  ),
                ] else ...[
                  ElevatedButton.icon(
                    key: const Key('submit_incident_button'),
                    onPressed: _handleSubmit,
                    icon: const Icon(Icons.send_rounded),
                    label: const Text(
                      'Submit Incident Report',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    style: ElevatedButton.styleFrom(
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(8),
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
