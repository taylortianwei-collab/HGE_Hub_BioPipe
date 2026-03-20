process REPORTING {
    tag "$sample_id"

    publishDir "${params.outdir}/06.tsv.report/${sample_id}", mode: 'copy'

    input:
      tuple val(sample_id),
            path(abundance), path(path_abundance)

    output:
      path("${sample_id}.tsv")

    script:
    """
    /usr/bin/python /opt/mNGS/bin/generate_analyte_report_v1.py \
  	--metaphlan $abundance \
  	--pathwayAbundance $path_abundance \
  	--reference ${params.ref_range} \
  	--species_list ${params.species_list} \
  	--output ${sample_id}.tsv
    """
}
